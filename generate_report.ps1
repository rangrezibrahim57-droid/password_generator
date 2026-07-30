$reportPath = "D:\aflan_pj\library_project_S\Library_Project_Report.docx"
$erMain = "D:\aflan_pj\library_project_S\er_diagram_main.png"
$erCard = "D:\aflan_pj\library_project_S\er_diagram_cardinality.png"

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$doc = $word.Documents.Add()
$sel = $word.Selection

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

function Add-Blank() {
    $global:sel.TypeParagraph()
}

function Add-PageBreak() {
    $global:sel.InsertBreak(7)
}

# Cover-like heading
Add-H1 "LIBRARY MANAGEMENT SYSTEM"
Add-P "Project Report"
Add-P "Technology Stack: Python Flask, MySQL, HTML, CSS, JavaScript"
Add-P "Prepared By: Aflan"
Add-P ("Generated On: " + (Get-Date).ToString("dd-MMM-yyyy"))
Add-PageBreak

# CHAPTER 1
Add-H1 "CHAPTER - 1"
Add-H1 "INTRODUCTION"
Add-P "The Library Management System is a web-based application that manages books, students, issue/return transactions, fines, and administration in one centralized platform."
Add-P "The system uses secure login, role-based access (Admin/Student), password hashing, and direct MySQL updates for all business operations."
Add-P "The project is designed to be beginner-friendly with clean structure and readable code while still providing professional functionality."

Add-H2 "1.1 Capstone Project Scope Document"
Add-H3 "Scope Document"
Add-P "The project scope includes student account management, book inventory management, issue/return workflow, fine calculation, overdue tracking, profile updates, activity logs, exports, reminders, and admin settings."
Add-H3 "Capstone Project Title"
Add-P "Library Management System"
Add-H3 "Group Members"
Add-P "Aflan (Project Developer)"
Add-H3 "Problem Statement"
Add-P "Manual library operations create delays, stock errors, overdue confusion, and weak reporting. This project solves these through automation and centralized data."
Add-H3 "Objectives"
Add-P "1. Automate core library workflows."
Add-P "2. Provide secure and role-based access."
Add-P "3. Maintain accurate inventory and issue records."
Add-P "4. Implement automatic fine and overdue logic."
Add-P "5. Improve reporting and administrative tracking."

Add-H2 "1.2 Capstone Project Description"
Add-P "Admin can manage books/students, configure settings, issue/return books, mark fines paid, and export data. Students can view dashboard details, fine history, previous books, and update profile."
Add-P "All modules are implemented in app.py without Blueprints to keep the architecture simple for beginners."

Add-H2 "1.3 Capstone Project Deliverables"
Add-P "Web Application: Role-based library management portal."
Add-P "Admin Panel: Books, students, issue/return, settings, logs, exports."
Add-P "Student Panel: Dashboard, fine details, profile update, history."
Add-P "Estimated Duration: 8 to 10 weeks."
Add-P "Estimated Cost: Academic project with minimal setup cost (open-source stack)."

Add-PageBreak

# CHAPTER 2
Add-H1 "CHAPTER - 2"
Add-H1 "WORK BREAKDOWN STRUCTURE, REQUIREMENTS, AND DESIGN"
Add-H2 "2.1 Work Breakdown Structure"
Add-P "Week 1: UI and base setup"
Add-P "Week 2: Database and authentication"
Add-P "Week 3: Book and student modules"
Add-P "Week 4: Issue/return and fine automation"
Add-P "Week 5: Dashboards and profile module"
Add-P "Week 6: Search, pagination, logs, exports"
Add-P "Week 7: Testing and bug fixing"
Add-P "Week 8: Final documentation and reporting"

Add-H2 "2.2 Risk Assessment"
Add-P "Key risks: data inconsistency, unauthorized access, downtime, and scaling challenges."
Add-P "Mitigations: validation checks, hashed passwords, role guards, pagination, and activity logs."

Add-H2 "2.3 Requirement Specifications"
Add-H3 "Functional Requirements"
Add-P "Authentication, role access, book and student CRUD (soft delete), issue/return, fine payment, settings, reports, logs, and exports."
Add-H3 "Non-Functional Requirements"
Add-P "Security, usability, reliability, maintainability, compatibility, and scalability."
Add-H3 "Hardware and Software Requirements"
Add-P "Hardware: i3/i5 processor, 4GB+ RAM, 20GB free storage."
Add-P "Software: Windows 10/11, Python 3.x, Flask, MySQL, VS Code."

Add-H2 "2.4 Design Specifications"
Add-H3 "System Design Architecture"
Add-P "User Interface Layer: HTML templates and static CSS/JS."
Add-P "Application Layer: Flask routes and helper functions."
Add-P "Database Layer: users, books, issued_books, settings, activity_logs."
Add-H3 "Data Flow Summary"
Add-P "All updates are written to MySQL and all dashboards fetch fresh values from database."
Add-P "Fine and overdue values are computed through helper functions and route logic."

Add-H3 "ER Diagram - Main Schema"
if (Test-Path $erMain) {
    $pic = $sel.InlineShapes.AddPicture($erMain)
    $pic.Width = 520
}
Add-P "Figure 2.1: ER Diagram matching current project database tables."

Add-H3 "ER Diagram - Cardinality View"
if (Test-Path $erCard) {
    $pic2 = $sel.InlineShapes.AddPicture($erCard)
    $pic2.Width = 500
}
Add-P "Figure 2.2: Cardinality of users, books, and issued_books relationships."

Add-PageBreak

# CHAPTER 3
Add-H1 "CHAPTER - 3"
Add-H1 "TECHNOLOGY STACK"
Add-H2 "3.1 HTML5"
Add-P "Used to structure forms, cards, tables, and dashboard sections."
Add-H2 "3.2 CSS"
Add-P "Used for card layouts, responsive design, spacing, status highlights, and chart bars."
Add-H2 "3.3 JavaScript"
Add-P "Used for simple confirmations and live search filtering."
Add-H2 "3.4 Python Flask"
Add-P "Used for routing, session handling, validation, SQL integration, and business logic."
Add-H2 "3.5 MySQL"
Add-P "Used for relational data management and transactional updates."

Add-PageBreak

# CHAPTER 4
Add-H1 "CHAPTER - 4"
Add-H1 "TESTING AND VALIDATION"
Add-H2 "4.1 Functional Testing"
Add-P "Unit testing of routes and helper functions."
Add-P "Integration testing across auth, books, students, and issue flows."
Add-P "System testing for end-to-end admin and student operations."

Add-H2 "4.2 Non-Functional Testing"
Add-P "Performance checks with pagination."
Add-P "Security checks for role restrictions and hashed password handling."
Add-P "Usability checks for responsive layout and clean navigation."

Add-H2 "4.3 Database Testing"
Add-P "Validated INSERT/UPDATE/SELECT flows for all core modules."
Add-P "Validated fine payment updates and due status transitions."

Add-H2 "4.4 Findings"
Add-P "Resolved UI alignment, filter consistency, and data validation issues."
Add-P "Added soft delete safety checks and logs for major actions."

Add-H2 "4.5 Advantages and Limitations"
Add-P "Advantages: automation, transparency, scalability basics, clean UI."
Add-P "Limitations: local deployment, no external notification service yet."

Add-PageBreak

# CHAPTER 5
Add-H1 "CHAPTER - 5"
Add-H1 "BUSINESS ASPECTS, CONCLUSION, AND REFERENCES"
Add-H2 "5.1 Business Aspects"
Add-P "The system reduces administrative effort and improves operational accuracy."
Add-P "It supports institutional use with low setup cost using open-source technologies."

Add-H2 "5.2 Conclusions and Recommendations"
Add-P "The project successfully delivers a professional and beginner-friendly LMS."
Add-P "Future enhancements: email reminders, mobile app integration, advanced analytics."

Add-H2 "References"
Add-P "Flask Official Docs: https://flask.palletsprojects.com/"
Add-P "MySQL Docs: https://dev.mysql.com/doc/"
Add-P "Werkzeug Docs: https://werkzeug.palletsprojects.com/"
Add-P "MDN Web Docs: https://developer.mozilla.org/"
Add-P "W3Schools: https://www.w3schools.com/"

$doc.SaveAs([ref]$reportPath)
$doc.Close()
$word.Quit()

Write-Output "SAVED: $reportPath"

