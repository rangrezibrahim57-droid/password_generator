$outDir = "D:\aflan_pj\library_project_S"

Add-Type -AssemblyName System.Drawing

function Draw-Box($g, $pen, $brush, $fontTitle, $fontText, $x, $y, $w, $h, $title, $lines) {
    $rect = New-Object System.Drawing.Rectangle($x, $y, $w, $h)
    $g.FillRectangle($brush, $rect)
    $g.DrawRectangle($pen, $rect)
    $g.DrawString($title, $fontTitle, [System.Drawing.Brushes]::MidnightBlue, ($x + 8), ($y + 6))
    $yy = $y + 32
    foreach ($line in $lines) {
        $g.DrawString($line, $fontText, [System.Drawing.Brushes]::Black, ($x + 8), $yy)
        $yy += 18
    }
}

function Draw-LineArrow($g, $pen, $x1, $y1, $x2, $y2) {
    $g.DrawLine($pen, $x1, $y1, $x2, $y2)
}

# Diagram 1: Main ER schema
$bmp1 = New-Object System.Drawing.Bitmap 1500, 950
$g1 = [System.Drawing.Graphics]::FromImage($bmp1)
$g1.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g1.Clear([System.Drawing.Color]::WhiteSmoke)

$pen = New-Object System.Drawing.Pen([System.Drawing.Color]::SteelBlue, 2)
$arrowPen = New-Object System.Drawing.Pen([System.Drawing.Color]::DarkSlateGray, 2)
$arrowPen.CustomEndCap = New-Object System.Drawing.Drawing2D.AdjustableArrowCap(5,7)
$fill = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
$fontTitle = New-Object System.Drawing.Font("Segoe UI", 12, [System.Drawing.FontStyle]::Bold)
$fontText = New-Object System.Drawing.Font("Segoe UI", 9, [System.Drawing.FontStyle]::Regular)
$fontHdr = New-Object System.Drawing.Font("Segoe UI", 18, [System.Drawing.FontStyle]::Bold)

$g1.DrawString("ER Diagram - Library Management System", $fontHdr, [System.Drawing.Brushes]::Navy, 420, 20)

Draw-Box $g1 $pen $fill $fontTitle $fontText 70 120 380 280 "users" @(
    "PK id",
    "full_name",
    "username",
    "register_number",
    "course, class_name, year_semester",
    "phone, email",
    "password_hash, role",
    "is_active, created_at"
)

Draw-Box $g1 $pen $fill $fontTitle $fontText 570 120 380 260 "books" @(
    "PK id",
    "title, author, isbn",
    "quantity",
    "image_url, description",
    "is_active, created_at"
)

Draw-Box $g1 $pen $fill $fontTitle $fontText 330 500 520 300 "issued_books" @(
    "PK id",
    "FK student_id -> users.id",
    "FK book_id -> books.id",
    "issue_date, due_date, returned_date",
    "status",
    "fine_amount, is_paid",
    "created_at"
)

Draw-Box $g1 $pen $fill $fontTitle $fontText 1040 160 360 180 "settings" @(
    "PK id",
    "fine_per_day",
    "max_books_per_student",
    "updated_at"
)

Draw-Box $g1 $pen $fill $fontTitle $fontText 1040 470 360 200 "activity_logs" @(
    "PK id",
    "FK user_id -> users.id (logical)",
    "action",
    "created_at"
)

Draw-LineArrow $g1 $arrowPen 450 250 570 250
$g1.DrawString("1:N", $fontText, [System.Drawing.Brushes]::DarkRed, 510, 230)

Draw-LineArrow $g1 $arrowPen 760 380 760 500
$g1.DrawString("book_id", $fontText, [System.Drawing.Brushes]::DarkRed, 770, 430)

Draw-LineArrow $g1 $arrowPen 260 400 470 500
$g1.DrawString("student_id", $fontText, [System.Drawing.Brushes]::DarkRed, 330, 430)

Draw-LineArrow $g1 $arrowPen 450 230 330 230
$g1.DrawString("users -> books (admin actions)", $fontText, [System.Drawing.Brushes]::Gray, 320, 205)

Draw-LineArrow $g1 $arrowPen 1040 570 850 620
$g1.DrawString("user_id logs", $fontText, [System.Drawing.Brushes]::DarkRed, 900, 580)

$file1 = Join-Path $outDir "er_diagram_main.png"
$bmp1.Save($file1, [System.Drawing.Imaging.ImageFormat]::Png)
$g1.Dispose()
$bmp1.Dispose()

# Diagram 2: Cardinality view
$bmp2 = New-Object System.Drawing.Bitmap 1400, 700
$g2 = [System.Drawing.Graphics]::FromImage($bmp2)
$g2.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g2.Clear([System.Drawing.Color]::White)

$g2.DrawString("ER Diagram - Cardinality View", $fontHdr, [System.Drawing.Brushes]::Navy, 430, 20)

Draw-Box $g2 $pen $fill $fontTitle $fontText 110 200 300 180 "users" @("id (PK)", "role = admin/student", "is_active")
Draw-Box $g2 $pen $fill $fontTitle $fontText 550 200 300 180 "issued_books" @("student_id (FK)", "book_id (FK)", "status, fine_amount")
Draw-Box $g2 $pen $fill $fontTitle $fontText 990 200 300 180 "books" @("id (PK)", "quantity", "is_active")

Draw-LineArrow $g2 $arrowPen 410 290 550 290
$g2.DrawString("1  ------<  N", $fontTitle, [System.Drawing.Brushes]::DarkRed, 430, 250)

Draw-LineArrow $g2 $arrowPen 850 290 990 290
$g2.DrawString("N  >------  1", $fontTitle, [System.Drawing.Brushes]::DarkRed, 860, 250)

$g2.DrawString("Relationship: One student can have many issue records; one book can appear in many issue records.", $fontText, [System.Drawing.Brushes]::Black, 130, 470)
$g2.DrawString("Fine and overdue status are computed and stored in issued_books.", $fontText, [System.Drawing.Brushes]::Black, 130, 500)

$file2 = Join-Path $outDir "er_diagram_cardinality.png"
$bmp2.Save($file2, [System.Drawing.Imaging.ImageFormat]::Png)
$g2.Dispose()
$bmp2.Dispose()

Write-Output "SAVED: $file1"
Write-Output "SAVED: $file2"
