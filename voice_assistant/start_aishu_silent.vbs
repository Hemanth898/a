Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "D:\voice_assistant"
WshShell.Run """C:\Users\Admin\AppData\Local\Programs\Python\Python311\python.exe"" ""D:\voice_assistant\main.py""", 0, False
Set WshShell = Nothing
