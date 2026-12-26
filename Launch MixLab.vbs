' Silent Windows launcher for MixLab in a standalone lab.
' Starts mixlab_server.py hidden on 127.0.0.1:8000 (if not already running)
' and opens MixLab in clean Chrome/Edge app mode with zero console window.
Option Explicit

Dim fso, sh, appDir, serverScript, url, probeUrl, pyCmd, i, up, browserExe, launchCmd
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")

appDir = fso.GetParentFolderName(WScript.ScriptFullName)
serverScript = appDir & "\mixlab_server.py"
url = "http://127.0.0.1:8000/"
probeUrl = "http://127.0.0.1:8000/api/roots"

If Not fso.FileExists(serverScript) Then
    MsgBox "Could not find mixlab_server.py in:" & vbCrLf & appDir, vbCritical, "MixLab"
    WScript.Quit 1
End If

If Not IsServerUp(probeUrl) Then
    pyCmd = FindPythonCommand(appDir)
    If pyCmd = "" Then
        MsgBox "Python 3 was not found on this PC." & vbCrLf & vbCrLf & _
               "Either extract the portable Python embeddable package into:" & vbCrLf & _
               appDir & "\python\" & vbCrLf & _
               "or install Python 3 from python.org.", vbCritical, "MixLab"
        WScript.Quit 1
    End If

    sh.CurrentDirectory = appDir
    sh.Run pyCmd & " """ & serverScript & """ --host 127.0.0.1 --port 8000", 0, False

    up = False
    For i = 1 To 40
        WScript.Sleep 200
        If IsServerUp(probeUrl) Then
            up = True
            Exit For
        End If
    Next

    If Not up Then
        MsgBox "MixLab local server did not start in time." & vbCrLf & _
               "Check that Z:\ (Loops) is reachable and Python 3 works on this PC.", vbExclamation, "MixLab"
        WScript.Quit 1
    End If
End If

browserExe = FindAppBrowser()
If browserExe <> "" Then
    launchCmd = """" & browserExe & """ --app=" & url & " --start-maximized"
    sh.Run launchCmd, 1, False
Else
    sh.Run url, 1, False
End If

' ---------------- Helpers ----------------
Function IsServerUp(checkUrl)
    Dim http, st
    IsServerUp = False
    On Error Resume Next
    Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    If Err.Number <> 0 Then
        Err.Clear
        Set http = CreateObject("MSXML2.XMLHTTP")
    End If
    If Err.Number = 0 Then
        Err.Clear
        http.setTimeouts 400, 400, 400, 500
        http.Open "GET", checkUrl, False
        http.Send
        If Err.Number = 0 Then
            st = http.Status
            If Err.Number = 0 Then
                If st >= 200 And st < 500 Then
                    IsServerUp = True
                End If
            End If
        End If
    End If
    Err.Clear
    On Error GoTo 0
End Function

Function FindPythonCommand(baseDir)
    Dim portablePyW, portablePy, localPyW
    FindPythonCommand = ""

    portablePyW = baseDir & "\python\pythonw.exe"
    If fso.FileExists(portablePyW) Then
        FindPythonCommand = """" & portablePyW & """"
        Exit Function
    End If

    portablePy = baseDir & "\python\python.exe"
    If fso.FileExists(portablePy) Then
        FindPythonCommand = """" & portablePy & """"
        Exit Function
    End If

    localPyW = sh.ExpandEnvironmentStrings("%LocalAppData%") & "\Microsoft\WindowsApps\pythonw.exe"
    If CommandExists("pythonw.exe") Then
        FindPythonCommand = "pythonw.exe"
        Exit Function
    End If

    If CommandExists("pyw.exe") Then
        FindPythonCommand = "pyw.exe -3"
        Exit Function
    End If

    If CommandExists("python.exe") Then
        FindPythonCommand = "python.exe"
        Exit Function
    End If

    If CommandExists("py.exe") Then
        FindPythonCommand = "py.exe -3"
        Exit Function
    End If

    If fso.FileExists(localPyW) Then
        FindPythonCommand = """" & localPyW & """"
        Exit Function
    End If
End Function

Function CommandExists(exeName)
    Dim rc
    CommandExists = False
    On Error Resume Next
    rc = sh.Run("cmd.exe /c where " & exeName & " >nul 2>&1", 0, True)
    If Err.Number = 0 And rc = 0 Then
        CommandExists = True
    End If
    On Error GoTo 0
End Function

Function FindAppBrowser()
    Dim candidates(5), p, envPath
    candidates(0) = sh.ExpandEnvironmentStrings("%ProgramFiles%\Google\Chrome\Application\chrome.exe")
    candidates(1) = sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe")
    candidates(2) = sh.ExpandEnvironmentStrings("%LocalAppData%\Google\Chrome\Application\chrome.exe")
    candidates(3) = sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe")
    candidates(4) = sh.ExpandEnvironmentStrings("%ProgramFiles%\Microsoft\Edge\Application\msedge.exe")
    candidates(5) = sh.ExpandEnvironmentStrings("%LocalAppData%\Microsoft\Edge\Application\msedge.exe")

    FindAppBrowser = ""
    For Each p In candidates
        If fso.FileExists(p) Then
            FindAppBrowser = p
            Exit Function
        End If
    Next
End Function
