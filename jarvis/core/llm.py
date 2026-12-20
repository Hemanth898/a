"""LLM integration with function calling and streaming."""
from __future__ import annotations
import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Any, AsyncGenerator, Dict, List, Optional, Callable
from enum import Enum

logger = logging.getLogger(__name__)


class LLMProvider(Enum):
    OLLAMA = "ollama"
    VLLM = "vllm"
    LLAMACPP = "llamacpp"
    OPENAI = "openai"


@dataclass
class LLMMessage:
    role: str  # system, user, assistant, tool
    content: str
    tool_calls: List[Dict] = None
    tool_call_id: str = None
    name: str = None  # for tool messages


@dataclass
class LLMResponse:
    content: str
    tool_calls: List[Dict] = None
    finish_reason: str = "stop"
    usage: Dict = None


class LLMClient:
    """Unified LLM client supporting multiple backends."""
    
    def __init__(self, config=None):
        self.config = config
        self.provider = self._detect_provider()
        self._client = None
        self._init_client()
    
    def _detect_provider(self) -> LLMProvider:
        engine = self.config.llm.engine if self.config else "ollama"
        try:
            return LLMProvider(engine.lower())
        except ValueError:
            return LLMProvider.OLLAMA
    
    def _init_client(self):
        if self.provider == LLMProvider.OLLAMA:
            self._init_ollama()
        elif self.provider == LLMProvider.VLLM:
            self._init_vllm()
        elif self.provider == LLMProvider.LLAMACPP:
            self._init_llamacpp()
        elif self.provider == LLMProvider.OPENAI:
            self._init_openai()
    
    def _init_ollama(self):
        try:
            import ollama
            self._client = ollama.AsyncClient(
                host=self.config.llm.base_url if self.config else "http://localhost:11434"
            )
            self._model = self.config.llm.model if self.config else "llama3:8b-instruct-q4_K_M"
            logger.info(f"Ollama client initialized: {self._model}")
        except ImportError:
            logger.error("ollama not installed. Run: pip install ollama")
    
    def _init_vllm(self):
        try:
            from openai import AsyncOpenAI
            self._client = AsyncOpenAI(
                base_url=self.config.llm.base_url if self.config else "http://localhost:8000/v1",
                api_key="not-needed"
            )
            self._model = self.config.llm.model if self.config else "llama3:8b-instruct-q4_K_M"
            logger.info(f"vLLM client initialized: {self._model}")
        except ImportError:
            logger.error("openai not installed. Run: pip install openai")
    
    def _init_llamacpp(self):
        try:
            from llama_cpp import Llama
            self._client = Llama(
                model_path=self.config.llm.model if self.config else "models/llama3-8b-q4.gguf",
                n_ctx=self.config.llm.context_window if self.config else 8192,
                n_gpu_layers=-1,  # Offload all to GPU
                verbose=False
            )
            logger.info("llama.cpp initialized")
        except ImportError:
            logger.error("llama_cpp not installed. Run: pip install llama_cpp_python")
    
    def _init_openai(self):
        try:
            from openai import AsyncOpenAI
            self._client = AsyncOpenAI()
            self._model = self.config.llm.model if self.config else "gpt-4o-mini"
            logger.info(f"OpenAI client initialized: {self._model}")
        except ImportError:
            logger.error("openai not installed. Run: pip install openai")
    
    async def chat(
        self,
        messages: List[LLMMessage],
        tools: List[Dict] = None,
        tool_choice: str = "auto",
        temperature: float = None,
        max_tokens: int = None,
        stream: bool = False
    ) -> LLMResponse:
        """Non-streaming chat completion."""
        if stream:
            raise ValueError("Use chat_stream for streaming")
        
        if self.provider == LLMProvider.OLLAMA:
            return await self._chat_ollama(messages, tools, tool_choice, temperature, max_tokens)
        elif self.provider in (LLMProvider.VLLM, LLMProvider.OPENAI):
            return await self._chat_openai(messages, tools, tool_choice, temperature, max_tokens)
        elif self.provider == LLMProvider.LLAMACPP:
            return await self._chat_llamacpp(messages, tools, tool_choice, temperature, max_tokens)
        
        return LLMResponse(content="No LLM backend available", finish_reason="error")
    
    async def chat_stream(
        self,
        messages: List[LLMMessage],
        tools: List[Dict] = None,
        tool_choice: str = "auto",
        temperature: float = None,
        max_tokens: int = None
    ) -> AsyncGenerator[str, None]:
        """Streaming chat completion. Yields text chunks."""
        if self.provider == LLMProvider.OLLAMA:
            async for chunk in self._chat_stream_ollama(messages, tools, tool_choice, temperature, max_tokens):
                yield chunk
        elif self.provider in (LLMProvider.VLLM, LLMProvider.OPENAI):
            async for chunk in self._chat_stream_openai(messages, tools, tool_choice, temperature, max_tokens):
                yield chunk
        elif self.provider == LLMProvider.LLAMACPP:
            async for chunk in self._chat_stream_llamacpp(messages, tools, tool_choice, temperature, max_tokens):
                yield chunk
    
    # Ollama implementation
    async def _chat_ollama(self, messages, tools, tool_choice, temperature, max_tokens) -> LLMResponse:
        opts = {
            "temperature": temperature or self.config.llm.temperature,
            "num_predict": max_tokens or self.config.llm.max_tokens,
        }
        
        # Convert messages
        ollama_messages = []
        for m in messages:
            msg = {"role": m.role, "content": m.content}
            if m.tool_calls:
                msg["tool_calls"] = m.tool_calls
            if m.tool_call_id:
                msg["tool_call_id"] = m.tool_call_id
            if m.name:
                msg["name"] = m.name
            ollama_messages.append(msg)
        
        response = await self._client.chat(
            model=self._model,
            messages=ollama_messages,
            tools=tools or None,
            options=opts
        )
        
        return LLMResponse(
            content=response["message"]["content"],
            tool_calls=response["message"].get("tool_calls"),
            finish_reason=response.get("done_reason", "stop"),
            usage={"prompt_tokens": response.get("prompt_eval_count", 0),
                   "completion_tokens": response.get("eval_count", 0)}
        )
    
    async def _chat_stream_ollama(self, messages, tools, tool_choice, temperature, max_tokens):
        opts = {
            "temperature": temperature or self.config.llm.temperature,
            "num_predict": max_tokens or self.config.llm.max_tokens,
        }
        
        ollama_messages = []
        for m in messages:
            msg = {"role": m.role, "content": m.content}
            if m.tool_calls:
                msg["tool_calls"] = m.tool_calls
            if m.tool_call_id:
                msg["tool_call_id"] = m.tool_call_id
            if m.name:
                msg["name"] = m.name
            ollama_messages.append(msg)
        
        stream = await self._client.chat(
            model=self._model,
            messages=ollama_messages,
            tools=tools or None,
            options=opts,
            stream=True
        )
        
        async for chunk in stream:
            if "message" in chunk and "content" in chunk["message"]:
                yield chunk["message"]["content"]
    
    # OpenAI/vLLM implementation
    async def _chat_openai(self, messages, tools, tool_choice, temperature, max_tokens) -> LLMResponse:
        openai_messages = []
        for m in messages:
            msg = {"role": m.role, "content": m.content}
            if m.tool_calls:
                msg["tool_calls"] = m.tool_calls
            if m.tool_call_id:
                msg["tool_call_id"] = m.tool_call_id
            if m.name:
                msg["name"] = m.name
            openai_messages.append(msg)
        
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=openai_messages,
            tools=tools or None,
            tool_choice=tool_choice,
            temperature=temperature or self.config.llm.temperature,
            max_tokens=max_tokens or self.config.llm.max_tokens
        )
        
        msg = response.choices[0].message
        return LLMResponse(
            content=msg.content or "",
            tool_calls=[{
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments}
            } for tc in msg.tool_calls] if msg.tool_calls else None,
            finish_reason=response.choices[0].finish_reason,
            usage=response.usage.model_dump() if response.usage else None
        )
    
    async def _chat_stream_openai(self, messages, tools, tool_choice, temperature, max_tokens):
        openai_messages = []
        for m in messages:
            msg = {"role": m.role, "content": m.content}
            if m.tool_calls:
                msg["tool_calls"] = m.tool_calls
            if m.tool_call_id:
                msg["tool_call_id"] = m.tool_call_id
            if m.name:
                msg["name"] = m.name
            openai_messages.append(msg)
        
        stream = await self._client.chat.completions.create(
            model=self._model,
            messages=openai_messages,
            tools=tools or None,
            tool_choice=tool_choice,
            temperature=temperature or self.config.llm.temperature,
            max_tokens=max_tokens or self.config.llm.max_tokens,
            stream=True
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    
    # llama.cpp implementation
    async def _chat_llamacpp(self, messages, tools, tool_choice, temperature, max_tokens) -> LLMResponse:
        # Convert to llama.cpp format
        prompt = self._messages_to_prompt(messages)
        
        # Run in executor since llama.cpp is sync
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self._client(
                prompt,
                max_tokens=max_tokens or self.config.llm.max_tokens,
                temperature=temperature or self.config.llm.temperature,
                stop=["<|eot_id|>", "<|end_of_text|>"],
                stream=False
            )
        )
        
        return LLMResponse(
            content=response["choices"][0]["text"],
            finish_reason="stop"
        )
    
    async def _chat_stream_llamacpp(self, messages, tools, tool_choice, temperature, max_tokens):
        prompt = self._messages_to_prompt(messages)
        
        loop = asyncio.get_event_loop()
        stream = await loop.run_in_executor(
            None,
            lambda: self._client(
                prompt,
                max_tokens=max_tokens or self.config.llm.max_tokens,
                temperature=temperature or self.config.llm.temperature,
                stop=["<|eot_id|>", "<|end_of_text|>"],
                stream=True
            )
        )
        
        for chunk in stream:
            if chunk["choices"][0]["text"]:
                yield chunk["choices"][0]["text"]
    
    def _messages_to_prompt(self, messages: List[LLMMessage]) -> str:
        """Convert messages to Llama 3 chat format."""
        prompt = ""
        for m in messages:
            if m.role == "system":
                prompt += f"<|start_header_id|>system<|end_header_id|>\n\n{m.content}<|eot_id|>"
            elif m.role == "user":
                prompt += f"<|start_header_id|>user<|end_header_id|>\n\n{m.content}<|eot_id|>"
            elif m.role == "assistant":
                prompt += f"<|start_header_id|>assistant<|end_header_id|>\n\n{m.content}<|eot_id|>"
            elif m.role == "tool":
                prompt += f"<|start_header_id|>ipython<|end_header_id|>\n\n{m.content}<|eot_id|>"
        prompt += "<|start_header_id|>assistant<|end_header_id|>\n\n"
        return prompt
    
    def get_model_info(self) -> Dict:
        return {
            "provider": self.provider.value,
            "model": self._model,
            "context_window": self.config.llm.context_window if self.config else 8192
        }


class LLMAgent:
    """
    High-level agent that manages conversation, tool calling, and memory.
    """
    
    def __init__(self, config=None, memory_manager=None, capability_registry=None):
        self.config = config
        self.client = LLMClient(config)
        self.memory = memory_manager
        self.capabilities = capability_registry
        self._system_prompt = config.llm.system_prompt if config else ""
    
    async def process(self, user_input: str, stream: bool = False) -> str:
        """Process user input through the full agent loop."""
        # Add to memory
        if self.memory:
            self.memory.add_user_message(user_input)
        
        # Get relevant long-term memories
        context = ""
        if self.memory:
            memories = await self.memory.recall(user_input, limit=3)
            if memories:
                context = "\n".join([f"- {m.content}" for m in memories])
                context = f"Relevant memories:\n{context}\n\n"
        
        # Build messages
        messages = self._build_messages(user_input, context)
        
        # Get available tools
        tools = self.capabilities.get_all_specs() if self.capabilities else None
        
        if stream:
            return await self._process_stream(messages, tools)
        else:
            return await self._process_complete(messages, tools)
    
    def _build_messages(self, user_input: str, context: str) -> List[LLMMessage]:
        messages = []
        
        if self._system_prompt:
            messages.append(LLMMessage(role="system", content=self._system_prompt))
        
        if context:
            messages.append(LLMMessage(role="system", content=context))
        
        # Add conversation history
        if self.memory:
            for msg in self.memory.get_conversation():
                if msg["role"] != "system":  # System already added
                    messages.append(LLMMessage(role=msg["role"], content=msg["content"]))
        
        # Current user input
        messages.append(LLMMessage(role="user", content=user_input))
        
        return messages
    
    async def _process_complete(self, messages: List[LLMMessage], tools: List[Dict]) -> str:
        """Process with full tool calling loop."""
        max_iterations = 5
        
        for iteration in range(max_iterations):
            response = await self.client.chat(messages, tools=tools)
            
            # Add assistant response to messages
            messages.append(LLMMessage(
                role="assistant",
                content=response.content,
                tool_calls=response.tool_calls
            ))
            
            # If no tool calls, we're done
            if not response.tool_calls:
                if self.memory:
                    self.memory.add_assistant_message(response.content)
                return response.content
            
            # Execute tool calls
            for tool_call in response.tool_calls:
                func = tool_call["function"]
                name = func["name"]
                args = json.loads(func["arguments"])
                
                try:
                    result = await self.capabilities.execute(name, args)
                    result_str = json.dumps(result) if not isinstance(result, str) else result
                except Exception as e:
                    result_str = f"Error: {str(e)}"
                
                # Add tool result
                messages.append(LLMMessage(
                    role="tool",
                    content=result_str,
                    tool_call_id=tool_call["id"],
                    name=name
                ))
                
                if self.memory:
                    self.memory.add_tool_result(result_str, name)
        
        return "Max iterations reached"
    
    async def _process_stream(self, messages: List[LLMMessage], tools: List[Dict]) -> AsyncGenerator[str, None]:
        """Streaming version - more complex with tool calls."""
        # For streaming with tools, we need to handle the full loop
        # This is a simplified version - full implementation buffers tool calls
        response_text = ""
        
        async for chunk in self.client.chat_stream(messages, tools=tools):
            response_text += chunk
            yield chunk
        
        # In a full implementation, we'd parse tool calls from the stream
        # and execute them, then continue streaming
        if self.memory:
            self.memory.add_assistant_message(response_text)
    
    async def execute_capability(self, name: str, args: Dict) -> Any:
        """Direct capability execution."""
        if self.capabilities:
            return await self.capabilities.execute(name, args)
        raise ValueError("No capability registry")


# Global instances
_llm_client: Optional[LLMClient] = None
_llm_agent: Optional[LLMAgent] = None


def get_llm_client(config=None) -> LLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient(config)
    return _llm_client


def get_llm_agent(config=None, memory=None, capabilities=None) -> LLMAgent:
    global _llm_agent
    if _llm_agent is None:
        _llm_agent = LLMAgent(config, memory, capabilities)
    return _llm_agent