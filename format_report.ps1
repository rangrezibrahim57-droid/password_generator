$reportPath = "D:\aflan_pj\library_project_S\Library_Project_Report.docx"

if (-not (Test-Path $reportPath)) {
    Write-Error "Report file not found: $reportPath"
    exit 1
}

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0

$doc = $word.Documents.Open($reportPath)

# Page setup similar to common college report style.
$doc.PageSetup.TopMargin = $word.CentimetersToPoints(2.54)
$doc.PageSetup.BottomMargin = $word.CentimetersToPoints(2.54)
$doc.PageSetup.LeftMargin = $word.CentimetersToPoints(2.54)
$doc.PageSetup.RightMargin = $word.CentimetersToPoints(2.54)

# Style formatting.
$normal = $doc.Styles.Item("Normal")
$normal.Font.Name = "Times New Roman"
$normal.Font.Size = 12
$normal.ParagraphFormat.LineSpacingRule = 1   # Single
$normal.ParagraphFormat.SpaceAfter = 6
$normal.ParagraphFormat.SpaceBefore = 0
$normal.ParagraphFormat.Alignment = 0          # Left

$h1 = $doc.Styles.Item("Heading 1")
$h1.Font.Name = "Times New Roman"
$h1.Font.Size = 16
$h1.Font.Bold = $true
$h1.ParagraphFormat.SpaceBefore = 12
$h1.ParagraphFormat.SpaceAfter = 6
$h1.ParagraphFormat.Alignment = 0

$h2 = $doc.Styles.Item("Heading 2")
$h2.Font.Name = "Times New Roman"
$h2.Font.Size = 14
$h2.Font.Bold = $true
$h2.ParagraphFormat.SpaceBefore = 10
$h2.ParagraphFormat.SpaceAfter = 6
$h2.ParagraphFormat.Alignment = 0

$h3 = $doc.Styles.Item("Heading 3")
$h3.Font.Name = "Times New Roman"
$h3.Font.Size = 12
$h3.Font.Bold = $true
$h3.ParagraphFormat.SpaceBefore = 8
$h3.ParagraphFormat.SpaceAfter = 4
$h3.ParagraphFormat.Alignment = 0

# Build cover page + TOC at beginning.
$startRange = $doc.Range(0, 0)
$startRange.InsertBefore("LIBRARY MANAGEMENT SYSTEM`r")
$coverRange = $doc.Range(0, 0)
$coverRange.Paragraphs.Item(1).Range.Style = "Title"
$coverRange.Paragraphs.Item(1).Range.ParagraphFormat.Alignment = 1 # Center

$sel = $word.Selection
$sel.HomeKey(6) # wdStory
$sel.MoveDown(5, 1) # wdLine
$sel.TypeText("A PROJECT REPORT`r")
$sel.TypeText("Submitted for Academic Evaluation`r`r")
$sel.TypeText("Technology: Python Flask, MySQL, HTML, CSS, JavaScript`r")
$sel.TypeText("Project Type: Web Application`r")
$sel.TypeText("Prepared By: Aflan`r")
$sel.TypeText("Date: " + (Get-Date).ToString("dd-MMM-yyyy") + "`r")
$sel.ParagraphFormat.Alignment = 1 # Center
$sel.Style = "Normal"

$sel.InsertBreak(7) # wdPageBreak
$sel.Style = "Heading 1"
$sel.ParagraphFormat.Alignment = 1
$sel.TypeText("TABLE OF CONTENTS")
$sel.TypeParagraph()
$sel.Style = "Normal"
$sel.ParagraphFormat.Alignment = 0

$tocRange = $sel.Range
$doc.TablesOfContents.Add($tocRange, $true, 1, 3)
$sel.EndKey(6) | Out-Null
$sel.InsertBreak(7) # wdPageBreak

# Update all TOC fields.
foreach ($toc in $doc.TablesOfContents) {
    $toc.Update() | Out-Null
}

# Add page numbers in footer (bottom center) for all sections.
foreach ($section in $doc.Sections) {
    $footer = $section.Footers.Item(1) # wdHeaderFooterPrimary
    $footer.Range.ParagraphFormat.Alignment = 1 # Center
    $footer.Range.Text = ""
    $null = $footer.Range.Fields.Add($footer.Range, 33) # wdFieldPage
}

$doc.Save()
$doc.Close()
$word.Quit()

Write-Output "FORMATTED: $reportPath"
