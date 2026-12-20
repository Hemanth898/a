"""Email plugin - read, send, search emails via IMAP/SMTP."""
from __future__ import annotations
import asyncio
import email
import imaplib
import smtplib
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from core.plugin import BasePlugin, PluginManifest
from core.config import get_settings

logger = logging.getLogger(__name__)


class EmailPlugin(BasePlugin):
    """Email management via IMAP/SMTP."""
    
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="email",
            version="1.0.0",
            description="Read, send, and search emails",
            author="JARVIS",
            provides=[
                "email.list_messages", "email.get_message", "email.send_message",
                "email.search_messages", "email.mark_read", "email.delete_message",
                "email.get_unread_count"
            ],
            config_schema={
                "provider": {"type": "string", "enum": ["imap", "gmail", "outlook"]},
                "imap_server": {"type": "string"},
                "imap_port": {"type": "integer", "default": 993},
                "smtp_server": {"type": "string"},
                "smtp_port": {"type": "integer", "default": 587},
                "username": {"type": "string"},
                "password": {"type": "string", "format": "password"}
            },
            tags=["productivity", "communication"]
        )
    
    async def initialize(self) -> bool:
        self.config = get_settings().email
        self.imap: Optional[imaplib.IMAP4_SSL] = None
        self._connect_task: Optional[asyncio.Task] = None
        
        if not all([self.config.imap_server, self.config.username, self.config.password]):
            logger.warning("Email not configured")
            return False
        
        return await self._connect()
    
    async def _connect(self) -> bool:
        try:
            self.imap = imaplib.IMAP4_SSL(self.config.imap_server, self.config.imap_port)
            await asyncio.get_event_loop().run_in_executor(
                None, self.imap.login, self.config.username, self.config.password
            )
            await asyncio.get_event_loop().run_in_executor(None, self.imap.select, "INBOX")
            logger.info("Email connected")
            return True
        except Exception as e:
            logger.error(f"Email connection failed: {e}")
            return False
    
    async def shutdown(self):
        if self.imap:
            try:
                await asyncio.get_event_loop().run_in_executor(None, self.imap.close)
                await asyncio.get_event_loop().run_in_executor(None, self.imap.logout)
            except:
                pass
    
    def _run_imap(self, func, *args):
        """Run IMAP command in executor."""
        return asyncio.get_event_loop().run_in_executor(None, func, *args)
    
    @BasePlugin.provides("email.list_messages", "List recent emails")
    async def list_messages(
        self,
        folder: str = "INBOX",
        limit: int = 20,
        unread_only: bool = False
    ) -> List[Dict]:
        """List email messages."""
        if not self.imap:
            return []
        
        try:
            await self._run_imap(self.imap.select, folder)
            criteria = "(UNSEEN)" if unread_only else "ALL"
            typ, data = await self._run_imap(self.imap.search, None, criteria)
            
            if typ != "OK":
                return []
            
            msg_ids = data[0].split()
            msg_ids = msg_ids[-limit:]  # Most recent
            
            messages = []
            for msg_id in reversed(msg_ids):
                typ, msg_data = await self._run_imap(self.imap.fetch, msg_id, "(RFC822)")
                if typ == "OK":
                    raw = msg_data[0][1]
                    msg = email.message_from_bytes(raw)
                    messages.append(self._parse_message(msg, msg_id.decode()))
            
            return messages
        except Exception as e:
            logger.error(f"List messages failed: {e}")
            return []
    
    @BasePlugin.provides("email.get_message", "Get full email content")
    async def get_message(self, message_id: str, folder: str = "INBOX") -> Dict:
        """Get full email."""
        if not self.imap:
            return {}
        
        try:
            await self._run_imap(self.imap.select, folder)
            typ, msg_data = await self._run_imap(self.imap.fetch, message_id.encode(), "(RFC822)")
            
            if typ == "OK":
                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)
                return self._parse_message(msg, message_id, full=True)
        except Exception as e:
            logger.error(f"Get message failed: {e}")
        return {}
    
    @BasePlugin.provides("email.search_messages", "Search emails")
    async def search_messages(
        self,
        query: str,
        folder: str = "INBOX",
        limit: int = 20
    ) -> List[Dict]:
        """Search emails."""
        if not self.imap:
            return []
        
        try:
            await self._run_imap(self.imap.select, folder)
            # Build IMAP search criteria
            criteria = f'(OR (FROM "{query}") (SUBJECT "{query}"))'
            typ, data = await self._run_imap(self.imap.search, None, criteria)
            
            if typ != "OK":
                return []
            
            msg_ids = data[0].split()[-limit:]
            messages = []
            for msg_id in reversed(msg_ids):
                typ, msg_data = await self._run_imap(self.imap.fetch, msg_id, "(RFC822)")
                if typ == "OK":
                    raw = msg_data[0][1]
                    msg = email.message_from_bytes(raw)
                    messages.append(self._parse_message(msg, msg_id.decode()))
            
            return messages
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []
    
    @BasePlugin.provides("email.send_message", "Send an email")
    async def send_message(
        self,
        to: str,
        subject: str,
        body: str,
        cc: str = "",
        bcc: str = "",
        html: bool = False
    ) -> bool:
        """Send email via SMTP."""
        try:
            msg = MIMEMultipart("alternative")
            msg["From"] = self.config.username
            msg["To"] = to
            msg["Subject"] = subject
            if cc:
                msg["Cc"] = cc
            
            if html:
                msg.attach(MIMEText(body, "html"))
            else:
                msg.attach(MIMEText(body, "plain"))
            
            recipients = [to]
            if cc:
                recipients.extend(cc.split(","))
            if bcc:
                recipients.extend(bcc.split(","))
            
            with smtplib.SMTP(self.config.smtp_server, self.config.smtp_port) as server:
                server.starttls()
                server.login(self.config.username, self.config.password)
                server.sendmail(self.config.username, recipients, msg.as_string())
            
            logger.info(f"Email sent to {to}")
            return True
        except Exception as e:
            logger.error(f"Send email failed: {e}")
            return False
    
    @BasePlugin.provides("email.mark_read", "Mark message as read/unread")
    async def mark_read(self, message_id: str, read: bool = True, folder: str = "INBOX") -> bool:
        """Mark message read/unread."""
        if not self.imap:
            return False
        
        try:
            await self._run_imap(self.imap.select, folder)
            flags = "\\Seen" if read else "\\Unseen"
            typ, _ = await self._run_imap(self.imap.store, message_id.encode(), "+FLAGS", flags)
            return typ == "OK"
        except Exception as e:
            logger.error(f"Mark read failed: {e}")
            return False
    
    @BasePlugin.provides("email.delete_message", "Delete a message")
    async def delete_message(self, message_id: str, folder: str = "INBOX") -> bool:
        """Delete message."""
        if not self.imap:
            return False
        
        try:
            await self._run_imap(self.imap.select, folder)
            typ, _ = await self._run_imap(
                self.imap.store, message_id.encode(), "+FLAGS", "\\Deleted"
            )
            if typ == "OK":
                await self._run_imap(self.imap.expunge)
            return typ == "OK"
        except Exception as e:
            logger.error(f"Delete failed: {e}")
            return False
    
    @BasePlugin.provides("email.get_unread_count", "Get unread count")
    async def get_unread_count(self, folder: str = "INBOX") -> int:
        """Get unread count."""
        if not self.imap:
            return 0
        
        try:
            await self._run_imap(self.imap.select, folder)
            typ, data = await self._run_imap(self.imap.search, None, "(UNSEEN)")
            if typ == "OK":
                return len(data[0].split())
        except Exception as e:
            logger.error(f"Unread count failed: {e}")
        return 0
    
    def _parse_message(self, msg, msg_id: str, full: bool = False) -> Dict:
        """Parse email message."""
        from email.header import decode_header
        
        def decode(val):
            if not val:
                return ""
            parts = decode_header(val)
            return " ".join(
                p[0].decode(p[1] or "utf-8") if isinstance(p[0], bytes) else p[0]
                for p in parts
            )
        
        body = ""
        html_body = ""
        
        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                if ctype == "text/plain" and not body:
                    body = part.get_payload(decode=True).decode(errors="ignore")
                elif ctype == "text/html" and not html_body:
                    html_body = part.get_payload(decode=True).decode(errors="ignore")
        else:
            body = msg.get_payload(decode=True).decode(errors="ignore")
        
        result = {
            "id": msg_id,
            "subject": decode(msg.get("Subject", "")),
            "from": decode(msg.get("From", "")),
            "to": decode(msg.get("To", "")),
            "date": msg.get("Date", ""),
            "body": body if full else body[:500],
            "has_attachments": any(
                part.get_content_disposition() == "attachment"
                for part in msg.walk()
            )
        }
        
        if full:
            result["html_body"] = html_body
        
        return result