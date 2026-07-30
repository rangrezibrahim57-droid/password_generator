$templatePath = "C:\Users\aflan\Downloads\Project-Report (1).docx"
$reportPath = "D:\aflan_pj\library_project_S\Library_Project_Report.docx"
$erMain = "D:\aflan_pj\library_project_S\er_diagram_main.png"
$erCard = "D:\aflan_pj\library_project_S\er_diagram_cardinality.png"

if (-not (Test-Path $templatePath)) {
    Write-Error "Template not found: $templatePath"
    exit 1
}

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0

$doc = $word.Documents.Open($templatePath)
$doc.SaveAs([ref]$reportPath)

# Clear main body text and keep template styling/page setup.
$mainRange = $doc.StoryRanges.Item(1)
$mainRange.Text = ""

$sel = $word.Selection
$sel.HomeKey(6) | Out-Null

function Add-H1($text) {
    $global:sel.Style = "Heading 1"
    $global:sel.TypeText($text)
    $global:sel.TypeParagraph()
}

function Add-H2($text) {
    $global:sel.Style = "Heading 2"
    $global:sel.TypeText($text)
    $global:sel.TypeParagraph()
}

function Add-H3($text) {
    $global:sel.Style = "Heading 3"
    $global:sel.TypeText($text)
    $global:sel.TypeParagraph()
}

function Add-P($text) {
    $global:sel.Style = "Normal"
    $global:sel.TypeText($text)
    $global:sel.TypeParagraph()
}

function Add-PageBreak() {
    $global:sel.InsertBreak(7) | Out-Null
}

function Add-Centered($text) {
    $global:sel.Style = "Normal"
    $global:sel.ParagraphFormat.Alignment = 1
    $global:sel.TypeText($text)
    $global:sel.TypeParagraph()
    $global:sel.ParagraphFormat.Alignment = 0
}

# Cover section (college-style simple).
Add-Centered "LIBRARY MANAGEMENT SYSTEM"
Add-Centered "PROJECT REPORT"
Add-Centered "Python Flask + MySQL + HTML/CSS/JavaScript"
Add-Centered "Prepared By: Aflan"
Add-Centered ("Date: " + (Get-Date).ToString("dd-MMM-yyyy"))
Add-PageBreak

# Table of contents
Add-H1 "TABLE OF CONTENTS"
$tocRange = $sel.Range
$doc.TablesOfContents.Add($tocRange, $true, 1, 3) | Out-Null
Add-PageBreak

# CHAPTER 1
Add-H1 "CHAPTER - 1"
Add-H1 "INTRODUCTION"
Add-P "The Library Management System is a role-based web application developed to digitize daily library operations in a college environment. The system centralizes book management, student records, issue-return workflow, overdue tracking, and fine processing into one platform."
Add-P "The project is built using Python Flask, MySQL, HTML, CSS, and JavaScript. It is designed to be beginner-friendly and easy to maintain, with all core logic implemented in app.py and simple template files."
Add-P "The system improves efficiency, reduces manual errors, and provides transparent data access for both Admin and Student users."

Add-H2 "1.1  Capstone Project Scope Document"
Add-H3 "Scope Document"
Add-P "The scope of the Library Management System is to provide a complete, secure, and easy-to-use platform for managing students, books, circulation records, fines, and reports."
Add-P "It supports both administrative and student-level operations with clear role separation, real-time database updates, and simple dashboard views."
Add-H3 "Capstone Project Title"
Add-P "Library Management System"
Add-H3 "Group Members"
Add-P "Aflan (Project Developer)"
Add-H3 "Problem Statement"
Add-P "Manual library workflows create delays in book issue/return updates, stock mismatches, and incorrect overdue/fine tracking. Administrators also face challenges in audit trails and reporting."
Add-P "This project solves those issues by automating workflows and storing all operations in MySQL with proper validation rules."
Add-H3 "Objectives"
Add-P "Automate student and book record management."
Add-P "Implement secure role-based authentication."
Add-P "Automate fine calculation and overdue detection."
Add-P "Enforce issue rules (stock checks, unpaid fine checks, max issue limits)."
Add-P "Provide logs, reminders, exports, and pagination for scalability."

Add-H2 "1.2  Capstone Project Description"
Add-P "Admin features include dashboard analytics, book CRUD with images/descriptions, student management, issue-return operations, settings configuration, activity logs, and CSV exports."
Add-P "Student features include personalized dashboard, available book cards, issued history, fine details, paid fine history, previous borrowing history, and profile updates."
Add-P "The system uses straightforward SQL queries and helper functions to keep business logic understandable for beginners."

Add-H2 "1.3  Capstone Project Deliverables"
Add-P "Web Application: End-to-end Library Management platform."
Add-P "Admin Panel: Books, students, issue-return, settings, logs, exports."
Add-P "Student Dashboard: Profile, issued books, fines, history, and updates."
Add-P "Estimated Duration: 8-10 weeks."
Add-P "Estimated Cost: Minimal (academic development using open-source technologies)."
Add-PageBreak

# CHAPTER 2
Add-H1 "CHAPTER - 2"
Add-H1 "Work Breakdown Structure - Deliverables"
Add-P "The project is divided into manageable modules to ensure structured implementation and testing."
Add-P "Main deliverables: Authentication, Books Module, Students Module, Issue-Return Module, Fine Automation, Dashboards, Activity Logs, CSV Export, Settings, and Documentation."

Add-H2 "2.1  Requirements  Specifications"
Add-H3 "2.1.1 Functional"
Add-P "Secure login/logout for Admin and Student roles."
Add-P "Book add, edit, soft delete, and stock tracking."
Add-P "Student add, edit, soft delete, and profile fields."
Add-P "Issue and return operations with constraints."
Add-P "Automatic overdue and fine calculations."
Add-P "Fine payment tracking (admin and student side)."
Add-P "Settings for fine-per-day and max books per student."
Add-P "Search, filters, reminders, pagination, logs, and exports."

Add-H3 "2.1.2  Non-functional(Quality Attributes)"
Add-P "Performance: Fast reads with pagination and filtered views."
Add-P "Security: Password hashing, role checks, and session validation."
Add-P "Reliability: Transaction-safe SQL updates for issue/return/fine actions."
Add-P "Usability: Clean UI with cards, tables, and simple navigation."
Add-P "Maintainability: Single app.py with helper functions and clear route comments."

Add-H3 "2.2.3  HARDWARE AND SOFTWARE REQUIREMENTS"
Add-P "Hardware: Intel i3/i5+, 4GB-8GB RAM, 20GB free space."
Add-P "Software: Windows 10/11, Python 3.x, Flask, MySQL, VS Code."

Add-H2 "2.2  Design Specifications"
Add-H3 "SYSTEM DESIGN ARCHITECTURE"
Add-P "User Interface Layer: HTML templates + CSS + JavaScript."
Add-P "Application Layer: Flask routes and helper functions in app.py."
Add-P "Database Layer: users, books, issued_books, settings, activity_logs."
Add-P "Flow: UI requests -> Flask route -> SQL query/update -> template response."

Add-H3 "ER Diagram"
if (Test-Path $erMain) {
    $pic1 = $sel.InlineShapes.AddPicture($erMain)
    $pic1.Width = 500
    $sel.TypeParagraph()
    Add-P "Figure 2.1: ER Diagram (Main Schema) for current project."
}
if (Test-Path $erCard) {
    $pic2 = $sel.InlineShapes.AddPicture($erCard)
    $pic2.Width = 500
    $sel.TypeParagraph()
    Add-P "Figure 2.2: ER Diagram (Cardinality View) for current project."
}

Add-H2 "2.4  Capstone Project Risk Assessment"
Add-P "Key risks include data inconsistency, invalid input formats, unauthorized access attempts, and database downtime."
Add-P "Mitigations include strict validations, role controls, session checks, activity logs, and backup strategy."
Add-PageBreak

# CHAPTER 3
Add-H1 "CHAPTER - 3"
Add-H2 "3.1 HTML5"
Add-P "Used for structure and semantic layout of dashboards, forms, and tables."
Add-H2 "3.1.2  CSS"
Add-P "Used for responsive layout, cards, clean table design, and professional spacing."
Add-H2 "3.1.3  JavaScript"
Add-P "Used for simple table search and action confirmation dialogs."
Add-H2 "3.1.4  Python Flask"
Add-P "Used as backend framework for routes, sessions, validations, and business logic."
Add-H2 "3.1.5  MYSQL"
Add-P "Used for relational storage, constraints, and transactional updates."
Add-PageBreak

# CHAPTER 4
Add-H1 "CHAPTER - 4"
Add-H2 "4.1 Test and Validation"
Add-P "Functional testing was performed for authentication, student/book CRUD, issue-return process, fine calculations, and profile updates."
Add-P "Integration testing verified interactions between users, books, issued_books, settings, and logs."
Add-P "System testing validated complete admin and student workflows."

Add-H2 "4.2 Test Approach"
Add-P "Manual testing for UI and workflow behavior."
Add-P "Black-box checks for functional correctness."
Add-P "White-box checks for SQL updates and route logic."
Add-P "End-to-end scenario testing from login to report/export."

Add-H2 "4.3 Features Not Tested"
Add-P "Third-party payment gateways and SMS/email notification integrations."
Add-P "Hardware-specific integrations such as barcode scanners."

Add-H2 "4.4 Findings"
Add-P "Issues fixed: pagination consistency, filtering logic, UI alignment, and data validation edge cases."
Add-P "Security and maintainability improved by removing plaintext password exposure and keeping hashed storage."

Add-H2 "4.5 Advantages and Limitations of the Library Management System"
Add-P "Advantages: automation, better transparency, reliable tracking, role-based access, and easier administration."
Add-P "Limitations: local deployment dependency and no external notification integration yet."
Add-PageBreak

# CHAPTER 5
Add-H1 "CHAPTER 5"
Add-H2 "5.1 Business Aspects"
Add-P "The project offers operational value through digitized records, faster circulation processing, and better compliance through activity logs and exports."
Add-P "Open-source technology stack keeps implementation cost low for educational institutions."

Add-H2 "5.2 Conclusions and Recommendations"
Add-P "The current system satisfies core library automation requirements with beginner-friendly architecture."
Add-P "Recommended future improvements: email reminders, mobile app integration, and advanced analytics."
Add-P "Routine backup and maintenance are recommended for long-term reliability."

Add-H2 "References"
Add-P "Flask Documentation: https://flask.palletsprojects.com/"
Add-P "MySQL Documentation: https://dev.mysql.com/doc/"
Add-P "Werkzeug Security: https://werkzeug.palletsprojects.com/"
Add-P "MDN Web Docs: https://developer.mozilla.org/"
Add-P "W3Schools: https://www.w3schools.com/"

# Update TOC and save.
foreach ($toc in $doc.TablesOfContents) {
    $toc.Update() | Out-Null
}

$doc.Save()
$doc.Close()
$word.Quit()

Write-Output "SAVED (strict template style): $reportPath"
