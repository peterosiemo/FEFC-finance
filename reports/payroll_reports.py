import os
import json
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from deductions.engine import view_payroll, generate_deduction_report

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet


# ---------------- Payroll Exports (Excel) ---------------- #
def export_payroll_summary_excel(month: int, year: int, filepath: str):
    """
    Export payroll summary (aggregated by region & church) into Excel.
    """
    data = view_payroll(month, year)

    wb = Workbook()
    ws = wb.active
    ws.title = f"Summary {month}-{year}"

    ws.append(["Region", "Church", "Pastors", "Gross Total", "Deductions Total", "Net Total"])

    # Aggregate
    summary = {}
    for row in data:
        key = (row["region"], row["church"])
        if key not in summary:
            summary[key] = {"count": 0, "gross": 0, "deductions": 0, "net": 0}
        summary[key]["count"] += 1
        summary[key]["gross"] += float(row["gross"])
        summary[key]["deductions"] += float(row["total_deductions"])
        summary[key]["net"] += float(row["net"])

    for (region, church), vals in summary.items():
        ws.append([
            region, church,
            vals["count"],
            vals["gross"],
            vals["deductions"],
            vals["net"]
        ])

    # Auto-width
    for col in ws.columns:
        max_len = max(len(str(cell.value)) for cell in col if cell.value)
        ws.column_dimensions[get_column_letter(col[0].column)].width = max_len + 2

    wb.save(filepath)
    return filepath


def export_payroll_detailed_excel(month: int, year: int, filepath: str):
    """
    Export detailed payroll (per pastor) into Excel.
    """
    data = view_payroll(month, year)

    wb = Workbook()
    ws = wb.active
    ws.title = f"Detailed {month}-{year}"

    ws.append([
        "Pastor", "Church", "Region", "Gross",
        "Tithe", "Sacco", "Loans", "Obligations",
        "Total Deductions", "Net", "Status"
    ])

    for row in data:
        deductions = {}
        if row["deductions"]:
            try:
                deductions = eval(row["deductions"])  # stored as JSON string
            except Exception:
                deductions = {}

        ws.append([
            row["pastor_name"],
            row["church"],
            row["region"],
            float(row["gross"]),
            float(deductions.get("tithe", 0)),
            float(deductions.get("sacco", 0)),
            sum(float(v) for k, v in deductions.items() if "loan" in k),
            float(deductions.get("obligation", 0)),
            float(row["total_deductions"]),
            float(row["net"]),
            row["status"]
        ])

    # Auto-width
    for col in ws.columns:
        max_len = max(len(str(cell.value)) for cell in col if cell.value)
        ws.column_dimensions[get_column_letter(col[0].column)].width = max_len + 2

    wb.save(filepath)
    return filepath


# ---------------- Payroll Exports (PDF) ---------------- #
def export_payroll_summary_pdf(month: int, year: int, filepath: str, region: str = None, church: str = None):
    """
    Export payroll summary (aggregated by region & church) into PDF.
    Optional filters:
        - region: only include one region
        - church: only include one church
    """
    data = view_payroll(month, year)

    # Apply filters
    if region:
        data = [row for row in data if row["region"] == region]
    if church:
        data = [row for row in data if row["church"] == church]

    # Aggregate
    summary = {}
    for row in data:
        key = (row["region"], row["church"])
        if key not in summary:
            summary[key] = {"count": 0, "gross": 0, "deductions": 0, "net": 0}
        summary[key]["count"] += 1
        summary[key]["gross"] += float(row["gross"])
        summary[key]["deductions"] += float(row["total_deductions"])
        summary[key]["net"] += float(row["net"])

    doc = SimpleDocTemplate(filepath, pagesize=landscape(A4))
    elements = []
    styles = getSampleStyleSheet()

    filter_title = f" (Region: {region})" if region else ""
    if church:
        filter_title += f" (Church: {church})"

    elements.append(Paragraph(f"Payroll Summary - {month}/{year}{filter_title}", styles["Title"]))
    elements.append(Spacer(1, 12))

    table_data = [["Region", "Church", "Pastors", "Gross Total", "Deductions Total", "Net Total"]]
    for (rname, cname), vals in summary.items():
        table_data.append([
            rname, cname,
            vals["count"],
            f"{vals['gross']:.2f}",
            f"{vals['deductions']:.2f}",
            f"{vals['net']:.2f}"
        ])

    table = Table(table_data)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))

    elements.append(table)
    doc.build(elements)
    return filepath


def export_payroll_detailed_pdf_grouped(month: int, year: int, filepath: str):
    """
    Export detailed payroll grouped by Region.
    Each pastor row includes full deductions breakdown.
    """
    data = view_payroll(month, year)

    # Group by region
    regions = {}
    for row in data:
        regions.setdefault(row["region"], []).append(row)

    doc = SimpleDocTemplate(filepath, pagesize=landscape(A4))
    elements = []
    styles = getSampleStyleSheet()

    elements.append(Paragraph(f"Payroll Detailed Report - {month}/{year}", styles["Title"]))
    elements.append(Spacer(1, 12))

    for region, pastors in regions.items():
        # Region subtitle
        elements.append(Paragraph(f"Region: {region}", styles["Heading2"]))
        elements.append(Spacer(1, 6))

        # Build dynamic deduction headers
        deduction_keys = set()
        for p in pastors:
            try:
                deductions = json.loads(p.get("deductions", "{}") or "{}")
            except Exception:
                deductions = {}
            deduction_keys.update(deductions.keys())
        deduction_keys = sorted(deduction_keys)

        # Table header
        headers = ["Pastor", "Church", "Gross"] + deduction_keys + ["Total Deductions", "Net", "Status"]
        table_data = [headers]

        # Region totals
        reg_gross, reg_deductions, reg_net = 0.0, 0.0, 0.0

        for p in pastors:
            try:
                deductions = json.loads(p.get("deductions", "{}") or "{}")
            except Exception:
                deductions = {}

            row_data = [
                p["pastor_name"],
                p["church"],
                f"{float(p['gross']):.2f}"
            ]

            # Fill deduction columns
            for k in deduction_keys:
                val = deductions.get(k, 0)
                if isinstance(val, dict):  # sacco_savings with amount
                    amount = float(val.get("amount", 0))
                elif isinstance(val, list):  # loans list
                    amount = sum(float(item.get("installment", 0)) for item in val)
                else:
                    amount = float(val)
                row_data.append(f"{amount:.2f}")

            # Add totals
            row_data.append(f"{float(p['total_deductions']):.2f}")
            row_data.append(f"{float(p['net']):.2f}")
            row_data.append(p["status"])

            reg_gross += float(p["gross"])
            reg_deductions += float(p["total_deductions"])
            reg_net += float(p["net"])

            table_data.append(row_data)

        # Add totals row for region
        total_row = ["", "Region Totals", f"{reg_gross:.2f}"]
        for _ in deduction_keys:
            total_row.append("-")
        total_row.append(f"{reg_deductions:.2f}")
        total_row.append(f"{reg_net:.2f}")
        total_row.append("")
        table_data.append(total_row)

        # Build table
        table = Table(table_data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.black),
            ("BACKGROUND", (0, 1), (-1, -2), colors.lightgrey),
            ("BACKGROUND", (0, -1), (-1, -1), colors.beige),
        ]))

        elements.append(table)
        elements.append(Spacer(1, 20))

    doc.build(elements)
    return filepath



# ---------------- Deduction Reports (New) ---------------- #
def export_deduction_report_excel(month: int, year: int, filepath: str):
    """
    Export aggregated deduction report into Excel.
    """
    report = generate_deduction_report(month, year)
    if not report:
        return None

    wb = Workbook()
    ws = wb.active
    ws.title = f"Deductions {month}-{year}"

    ws.append([f"Deduction Report - {month}/{year}"])
    ws.append([])
    ws.append(["Deduction Type", "Total Amount"])

    for key, value in report["deduction_totals"].items():
        ws.append([key, value])

    ws.append([])
    ws.append(["Grand Totals"])
    ws.append(["Gross", report["grand_totals"]["gross"]])
    ws.append(["Total Deductions", report["grand_totals"]["deductions"]])
    ws.append(["Net", report["grand_totals"]["net"]])

    # Auto-width
    for col in ws.columns:
        max_len = max(len(str(cell.value)) for cell in col if cell.value)
        ws.column_dimensions[get_column_letter(col[0].column)].width = max_len + 2

    wb.save(filepath)
    return filepath


def export_deduction_report_pdf(month: int, year: int, filepath: str):
    """
    Export aggregated deduction report into PDF.
    """
    report = generate_deduction_report(month, year)
    if not report:
        return None

    doc = SimpleDocTemplate(filepath, pagesize=A4)
    elements = []
    styles = getSampleStyleSheet()

    elements.append(Paragraph(f"Deduction Report - {month}/{year}", styles["Title"]))
    elements.append(Spacer(1, 12))

    table_data = [["Deduction Type", "Total Amount"]]
    for key, value in report["deduction_totals"].items():
        table_data.append([key, value])

    table = Table(table_data, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.gray),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
    ]))
    elements.append(table)

    elements.append(Spacer(1, 20))
    elements.append(Paragraph("Grand Totals", styles["Heading2"]))
    elements.append(Paragraph(f"Gross: {report['grand_totals']['gross']}", styles["Normal"]))
    elements.append(Paragraph(f"Total Deductions: {report['grand_totals']['deductions']}", styles["Normal"]))
    elements.append(Paragraph(f"Net: {report['grand_totals']['net']}", styles["Normal"]))

    doc.build(elements)
    return filepath




def export_tithe_report_pdf(month: int, year: int, filepath: str):
    """
    Export tithe deduction report (pastor list + tithe deducted).
    """
    data = view_payroll(month, year)
    doc = SimpleDocTemplate(filepath, pagesize=landscape(A4))
    elements, styles = [], getSampleStyleSheet()

    elements.append(Paragraph(f"Tithe Report - {month}/{year}", styles["Title"]))
    elements.append(Spacer(1, 12))

    table_data = [["Pastor", "Church", "Region", "Tithe"]]

    for row in data:
        try:
            deductions = json.loads(row.get("deductions", "{}") or "{}")
        except Exception:
            deductions = {}

        tithe = deductions.get("tithe", 0)
        if tithe:  # only include if deducted
            table_data.append([
                row["pastor_name"],
                row["church"],
                row["region"],
                f"{float(tithe):.2f}"
            ])

    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.green),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.black),
    ]))

    elements.append(table)
    doc.build(elements)
    return filepath


def export_loans_report_pdf(month: int, year: int, filepath: str):
    """
    Export loans repayment deduction report.
    """
    data = view_payroll(month, year)
    doc = SimpleDocTemplate(filepath, pagesize=landscape(A4))
    elements, styles = [], getSampleStyleSheet()

    elements.append(Paragraph(f"Loans Report - {month}/{year}", styles["Title"]))
    elements.append(Spacer(1, 12))

    table_data = [["Pastor", "Church", "Region", "Loan ID", "Installment", "Remaining Balance"]]

    for row in data:
        try:
            deductions = json.loads(row.get("deductions", "{}") or "{}")
        except Exception:
            deductions = {}

        loans = deductions.get("loans", [])
        if loans:
            for loan in loans:
                table_data.append([
                    row["pastor_name"],
                    row["church"],
                    row["region"],
                    loan.get("loan_id", ""),
                    loan.get("installment", "0.00"),
                    loan.get("new_balance", "0.00")
                ])

    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.red),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.black),
    ]))

    elements.append(table)
    doc.build(elements)
    return filepath


def export_obligations_report_pdf(month: int, year: int, filepath: str):
    """
    Export obligations deduction report.
    """
    data = view_payroll(month, year)
    doc = SimpleDocTemplate(filepath, pagesize=landscape(A4))
    elements, styles = [], getSampleStyleSheet()

    elements.append(Paragraph(f"Obligations Report - {month}/{year}", styles["Title"]))
    elements.append(Spacer(1, 12))

    table_data = [["Pastor", "Church", "Region", "Obligation", "Amount"]]

    for row in data:
        try:
            deductions = json.loads(row.get("deductions", "{}") or "{}")
        except Exception:
            deductions = {}

        # Obligations = everything not in standard static deductions
        skip_keys = {
            "tithe", "sacco_savings", "loans",
            "welfare", "baraza_council",
            "bishop_office", "annual_conf_accommodation"
        }

        for key, val in deductions.items():
            if key in skip_keys:
                continue
            try:
                amount = float(val)
            except Exception:
                continue
            if amount > 0:
                table_data.append([
                    row["pastor_name"],
                    row["church"],
                    row["region"],
                    key,
                    f"{amount:.2f}"
                ])

    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.blue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.black),
    ]))

    elements.append(table)
    doc.build(elements)
    return filepath
