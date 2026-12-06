Option Explicit
Dim shell, fs, root, pythonw, script
Set shell = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
root = fs.GetParentFolderName(WScript.ScriptFullName)
pythonw = fs.BuildPath(root, ".venv\Scripts\pythonw.exe")
script = fs.BuildPath(root, "pc-hub\desktop_app.py")
If Not fs.FileExists(pythonw) Then
    WScript.Echo "Python environment not found. Install project dependencies first."
    WScript.Quit 1
End If
shell.CurrentDirectory = root
shell.Run Chr(34) & pythonw & Chr(34) & " " & Chr(34) & script & Chr(34), 0, False
