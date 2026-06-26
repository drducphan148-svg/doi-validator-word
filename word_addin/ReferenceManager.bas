'=============================================================================
' ReferenceManager.bas — VBA Macro cho Microsoft Word
' Tích hợp với DOI Validator Python backend
'
' Tính năng:
'   1. Kiểm tra tài liệu tham khảo (gọi Python script)
'   2. Đánh số tự động
'   3. Tạo danh mục tài liệu tham khảo
'   4. Tra cứu DOI nhanh
'
' Cài đặt:
'   1. Mở Word > View > Macros > Create
'   2. Copy-Paste code này vào module
'   3. Chạy: ReferenceManagerUI để mở giao diện
'=============================================================================

'---------------------------------------------------------------------------
' Hằng số
'---------------------------------------------------------------------------
Private Const PYTHON_CMD As String = "python3"
Private Const SCRIPT_DIR As String = "/Users/phanduc/Desktop/ĐỀ TÀI/doi-validator-word"

'---------------------------------------------------------------------------
' UserForm mô phỏng (dùng InputBox + MsgBox)
' Thực tế nên tạo UserForm trong VBA Editor
'---------------------------------------------------------------------------

' Main UI
Sub ReferenceManagerUI()
    Dim choice As String
    choice = InputBox( _
        "CHỨC NĂNG:" & vbCrLf & _
        "  1. Kiểm tra tài liệu" & vbCrLf & _
        "  2. Xác thực Crossref" & vbCrLf & _
        "  3. Đánh số tự động" & vbCrLf & _
        "  4. Tra cứu DOI" & vbCrLf & _
        "  5. Tạo báo cáo" & vbCrLf & _
        vbCrLf & _
        "Nhập số (1-5):", _
        "DOI Validator for Word", _
        "1" _
    )
    
    If choice = "" Then Exit Sub
    
    Select Case Val(choice)
        Case 1: Call CheckDocument
        Case 2: Call ValidateCrossref
        Case 3: Call AutoNumber
        Case 4: Call LookupDOI
        Case 5: Call GenerateReport
        Case Else: MsgBox "Lựa chọn không hợp lệ!", vbExclamation, "Lỗi"
    End Select
End Sub

'---------------------------------------------------------------------------
' 1. Kiểm tra tài liệu
'---------------------------------------------------------------------------
Sub CheckDocument()
    Dim docPath As String
    docPath = ActiveDocument.FullName
    
    If docPath = "" Then
        MsgBox "Vui lòng lưu document trước!", vbExclamation, "Lỗi"
        Exit Sub
    End If
    
    Dim cmd As String
    cmd = PYTHON_CMD & " """ & SCRIPT_DIR & "/scripts/check_document.py"" """ & docPath & """"
    
    Dim result As String
    result = RunPython(cmd)
    
    If result <> "" Then
        ' Hiển thị kết quả trong document mới
        ShowResultInDocument "KẾT QUẢ KIỂM TRA", result
    End If
End Sub

'---------------------------------------------------------------------------
' 2. Xác thực Crossref
'---------------------------------------------------------------------------
Sub ValidateCrossref()
    Dim docPath As String
    docPath = ActiveDocument.FullName
    
    If docPath = "" Then
        MsgBox "Vui lòng lưu document trước!", vbExclamation, "Lỗi"
        Exit Sub
    End If
    
    Dim cmd As String
    cmd = PYTHON_CMD & " """ & SCRIPT_DIR & "/scripts/check_document.py"" """ & docPath & """ --crossref"
    
    Dim result As String
    result = RunPython(cmd)
    
    If result <> "" Then
        ShowResultInDocument "KẾT QUẢ XÁC THỰC CROSSREF", result
    End If
End Sub

'---------------------------------------------------------------------------
' 3. Đánh số tự động
'---------------------------------------------------------------------------
Sub AutoNumber()
    Dim docPath As String
    docPath = ActiveDocument.FullName
    
    If docPath = "" Then
        MsgBox "Vui lòng lưu document trước!", vbExclamation, "Lỗi"
        Exit Sub
    End If
    
    ' Hỏi có muốn ghi đè không
    Dim overwrite As VbMsgBoxResult
    overwrite = MsgBox("Ghi đè file gốc?", vbYesNoCancel + vbQuestion, "Đánh số tự động")
    
    If overwrite = vbCancel Then Exit Sub
    
    Dim inplaceFlag As String
    If overwrite = vbYes Then
        inplaceFlag = "--inplace"
    Else
        inplaceFlag = ""
    End If
    
    Dim cmd As String
    cmd = PYTHON_CMD & " """ & SCRIPT_DIR & "/scripts/auto_number_refs.py"" """ _
        & docPath & """ " & inplaceFlag
    
    Dim result As String
    result = RunPython(cmd)
    
    If result <> "" Then
        MsgBox result, vbInformation, "Hoàn tất"
    End If
End Sub

'---------------------------------------------------------------------------
' 4. Tra cứu DOI
'---------------------------------------------------------------------------
Sub LookupDOI()
    Dim doi As String
    doi = InputBox("Nhập DOI cần tra cứu:", "Tra cứu DOI", "10.")
    
    If doi = "" Then Exit Sub
    
    Dim cmd As String
    cmd = PYTHON_CMD & " -m src.cli doi """ & doi & """"
    cmd = "cd """ & SCRIPT_DIR & """ && " & cmd
    
    Dim result As String
    result = RunPython(cmd)
    
    If result <> "" Then
        ShowResultInDocument "THÔNG TIN DOI: " & doi, result
    End If
End Sub

'---------------------------------------------------------------------------
' 5. Tạo báo cáo
'---------------------------------------------------------------------------
Sub GenerateReport()
    Dim docPath As String
    docPath = ActiveDocument.FullName
    
    If docPath = "" Then
        MsgBox "Vui lòng lưu document trước!", vbExclamation, "Lỗi"
        Exit Sub
    End If
    
    Dim cmd As String
    cmd = PYTHON_CMD & " -m src.cli report """ & docPath & """"
    cmd = "cd """ & SCRIPT_DIR & """ && " & cmd
    
    Dim result As String
    result = RunPython(cmd)
    
    If result <> "" Then
        ShowResultInDocument "BÁO CÁO TÀI LIỆU THAM KHẢO", result
    End If
End Sub

'---------------------------------------------------------------------------
' Helper: chạy Python và đọc output
'---------------------------------------------------------------------------
Private Function RunPython(cmd As String) As String
    Dim wsh As Object
    Set wsh = CreateObject("WScript.Shell")
    
    On Error GoTo errHandler
    
    ' Chạy ẩn và đọc output
    Dim exec As Object
    Set exec = wsh.Exec(cmd)
    
    ' Đợi tối đa 30 giây
    Dim startTime As Double
    startTime = Timer
    
    Do While exec.Status = 0
        DoEvents
        If Timer > startTime + 30 Then
            exec.Terminate
            RunPython = "TIMEOUT: Quá 30 giây"
            Exit Function
        End If
    Loop
    
    ' Đọc output
    Dim output As String
    output = exec.StdOut.ReadAll()
    
    If output = "" Then
        output = exec.StdErr.ReadAll()
    End If
    
    RunPython = output
    Exit Function
    
errHandler:
    RunPython = "LỖI: " & Err.Description
End Function

'---------------------------------------------------------------------------
' Helper: hiển thị kết quả trong document mới
'---------------------------------------------------------------------------
Private Sub ShowResultInDocument(title As String, content As String)
    Dim newDoc As Document
    Set newDoc = Documents.Add
    
    With newDoc.Content
        .InsertBefore title & vbCrLf & String(Len(title), "=") & vbCrLf & vbCrLf
        .InsertAfter content
    End With
    
    ' Format
    newDoc.Paragraphs(1).Range.Bold = True
    newDoc.Paragraphs(1).Font.Size = 14
End Sub

'---------------------------------------------------------------------------
' Ribbon XML (để thêm tab vào Word Ribbon)
' 
' File .customUI\customUI14.xml:
' <customUI xmlns="http://schemas.microsoft.com/office/2009/07/customui">
'   <ribbon>
'     <tabs>
'       <tab id="tabDOI" label="DOI Validator">
'         <group id="groupRef" label="References">
'           <button id="btnCheck" label="Check" onAction="ReferenceManagerUI"
'                   imageMso="ReviewCompareMenu" size="large"/>
'         </group>
'       </tab>
'     </tabs>
'   </ribbon>
' </customUI>
'---------------------------------------------------------------------------

' Thông báo cho người dùng
Sub ShowHelp()
    MsgBox _
        "DOI VALIDATOR FOR WORD" & vbCrLf & _
        "======================" & vbCrLf & _
        vbCrLf & _
        "Yêu cầu: Python 3 + requests + python-docx" & vbCrLf & _
        "Cài đặt: pip install requests python-docx" & vbCrLf & _
        vbCrLf & _
        "Các chức năng:" & vbCrLf & _
        "1. Check      - Phân tích document" & vbCrLf & _
        "2. Crossref   - Xác thực qua Crossref API" & vbCrLf & _
        "3. Auto-Number- Đánh số tự động" & vbCrLf & _
        "4. DOI Lookup - Tra cứu DOI" & vbCrLf & _
        "5. Report     - Tạo báo cáo", _
        vbInformation, "Hướng dẫn"
End Sub
