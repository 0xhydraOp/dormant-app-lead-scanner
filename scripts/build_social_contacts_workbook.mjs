import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const inputCsv = "output/social_scan_contact_enriched.csv";
const outputCsv = "output/dormant_projects_social_contacts.csv";
const outputXlsx = "output/dormant_projects_social_contacts.xlsx";

function parseCsvRows(text) {
  const rows = [];
  let row = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    const next = text[i + 1];
    if (quoted) {
      if (char === '"' && next === '"') {
        field += '"';
        i += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        field += char;
      }
    } else if (char === '"') {
      quoted = true;
    } else if (char === ",") {
      row.push(field);
      field = "";
    } else if (char === "\n") {
      row.push(field);
      rows.push(row);
      row = [];
      field = "";
    } else if (char !== "\r") {
      field += char;
    }
  }
  if (field.length || row.length) {
    row.push(field);
    rows.push(row);
  }
  return rows.filter((item) => item.some((cell) => cell !== ""));
}

function csvEscape(value) {
  const text = String(value ?? "");
  if (/[",\n\r]/.test(text)) return `"${text.replace(/"/g, '""')}"`;
  return text;
}

function writeCsv(rows, columns) {
  const lines = [columns.map(csvEscape).join(",")];
  for (const row of rows) {
    lines.push(columns.map((column) => csvEscape(row[column])).join(","));
  }
  return lines.join("\n");
}

function splitLinks(value) {
  return String(value || "")
    .split(";")
    .map((item) => item.trim())
    .filter(Boolean);
}

function socialType(link) {
  const lower = link.toLowerCase();
  if (lower.includes("linkedin.com")) return "LinkedIn";
  if (lower.includes("github.com")) return "GitHub";
  if (lower.includes("gitlab.com")) return "GitLab";
  if (lower.includes("facebook.com")) return "Facebook";
  if (lower.includes("twitter.com") || lower.includes("x.com")) return "Twitter/X";
  if (lower.includes("instagram.com")) return "Instagram";
  if (lower.includes("youtube.com")) return "YouTube";
  if (lower.includes("t.me") || lower.includes("telegram")) return "Telegram";
  if (lower.includes("medium.com")) return "Medium";
  return "Other";
}

function yesNo(value) {
  return value ? "Yes" : "No";
}

function columnLetter(index) {
  let n = index + 1;
  let result = "";
  while (n > 0) {
    const rem = (n - 1) % 26;
    result = String.fromCharCode(65 + rem) + result;
    n = Math.floor((n - 1) / 26);
  }
  return result;
}

const sourceText = await fs.readFile(inputCsv, "utf8");
const parsed = parseCsvRows(sourceText);
const headers = parsed[0];
const sourceRows = parsed.slice(1).map((values) => {
  const row = {};
  headers.forEach((header, index) => {
    row[header] = values[index] ?? "";
  });
  return row;
});

const socialRows = [];
for (const row of sourceRows) {
  const links = splitLinks(row.social_links);
  if (!links.length) continue;
  socialRows.push({
    Priority: row.acquisition_priority || "",
    Score: Number(row.score || 0),
    "Developer Name": row.developer_name || "",
    "Primary Email": row.play_store_email || row.developer_email || "",
    "All Emails": row.all_emails || "",
    "Website Emails": row.website_emails || "",
    "Phone Links": row.website_phones || "",
    "Social Types": [...new Set(links.map(socialType))].join(", "),
    "Social/Profile Links": links.join("\n"),
    "Developer Website": row.developer_website || "",
    "Website Status": row.website_status_live || row.website_status || "",
    "Privacy Policy": row.privacy_policy_url || "",
    "App Name": row.app_name || "",
    Package: row.package_name || "",
    Category: row.category || "",
    Installs: Number(row.installs || 0),
    "Installs Text": row.installs_text || "",
    "Last Updated": row.last_updated || "",
    Rating: Number(row.rating || 0),
    Reviews: Number(row.reviews || 0),
    "Risk Flags": row.risk_flags || "",
    "Lead Reasons": row.lead_reasons || "",
    "App URL": row.app_url || "",
    "Developer URL": row.developer_profile_url || "",
    "Pages Checked": row.website_pages_checked || "",
  });
}

socialRows.sort((a, b) => {
  if (b.Score !== a.Score) return b.Score - a.Score;
  return b.Installs - a.Installs;
});

const columns = [
  "Priority",
  "Score",
  "Developer Name",
  "Primary Email",
  "All Emails",
  "Website Emails",
  "Phone Links",
  "Social Types",
  "Social/Profile Links",
  "Developer Website",
  "Website Status",
  "Privacy Policy",
  "App Name",
  "Package",
  "Category",
  "Installs",
  "Installs Text",
  "Last Updated",
  "Rating",
  "Reviews",
  "Risk Flags",
  "Lead Reasons",
  "App URL",
  "Developer URL",
  "Pages Checked",
];

await fs.writeFile(outputCsv, writeCsv(socialRows, columns), "utf8");

const workbook = Workbook.create();
const summary = workbook.worksheets.add("Summary");
const leads = workbook.worksheets.add("Social Leads");

summary.showGridLines = false;
leads.showGridLines = false;

const typeCounts = new Map();
for (const row of socialRows) {
  for (const type of row["Social Types"].split(",").map((item) => item.trim()).filter(Boolean)) {
    typeCounts.set(type, (typeCounts.get(type) || 0) + 1);
  }
}
const topTypes = [...typeCounts.entries()].sort((a, b) => b[1] - a[1]);
const maxScore = socialRows.reduce((max, row) => Math.max(max, row.Score), 0);
const highPriority = socialRows.filter((row) => row.Priority.toLowerCase() === "high").length;

summary.getRange("A1:H1").merge();
summary.getRange("A1").values = [["Dormant Projects With Social Contact Details"]];
summary.getRange("A1").format = {
  fill: "#0F172A",
  font: { bold: true, color: "#FFFFFF", size: 18 },
};
summary.getRange("A3:B8").values = [
  ["Total social-contact leads", socialRows.length],
  ["Source dormant developers checked", sourceRows.length],
  ["High priority leads", highPriority],
  ["Best score", maxScore],
  ["Generated", new Date().toISOString()],
  ["CSV copy preserved", "Yes"],
];
summary.getRange("A3:A8").format = {
  fill: "#DBEAFE",
  font: { bold: true, color: "#0F172A" },
};
summary.getRange("D3:E3").values = [["Social Type", "Lead Count"]];
summary.getRange("D3:E3").format = {
  fill: "#164E63",
  font: { bold: true, color: "#FFFFFF" },
};
if (topTypes.length) {
  summary.getRange(`D4:E${3 + topTypes.length}`).values = topTypes;
}
summary.getRange("A:A").format.columnWidth = 28;
summary.getRange("B:B").format.columnWidth = 18;
summary.getRange("D:D").format.columnWidth = 18;
summary.getRange("E:E").format.columnWidth = 14;
summary.getRange("A10:H13").merge(true);
summary.getRange("A10:H13").values = [
  ["Note"],
  ["This workbook includes only dormant Google Play projects where public social/profile contact links were found on developer websites or linked profile pages."],
  ["Use these contacts for manual acquisition research and official app-transfer due diligence only."],
  ["The CSV source files were not removed."],
];
summary.getRange("A10:H13").format = {
  fill: "#F8FAFC",
  font: { color: "#334155" },
  wrapText: true,
};

const matrix = [columns, ...socialRows.map((row) => columns.map((column) => row[column]))];
const rowCount = matrix.length;
const colCount = columns.length;
const lastCol = columnLetter(colCount - 1);
leads.getRange(`A1:${lastCol}${rowCount}`).values = matrix;
leads.freezePanes.freezeRows(1);
leads.freezePanes.freezeColumns(3);

const header = leads.getRange(`A1:${lastCol}1`);
header.format = {
  fill: "#164E63",
  font: { bold: true, color: "#FFFFFF" },
  wrapText: true,
};
header.format.rowHeightPx = 42;

const table = leads.tables.add(`A1:${lastCol}${rowCount}`, true, "SocialContactLeads");
table.style = "TableStyleMedium2";
table.showFilterButton = true;
table.showBandedRows = true;

const widths = {
  A: 12,
  B: 10,
  C: 28,
  D: 30,
  E: 42,
  F: 34,
  G: 20,
  H: 22,
  I: 58,
  J: 38,
  K: 16,
  L: 44,
  M: 34,
  N: 34,
  O: 18,
  P: 14,
  Q: 16,
  R: 14,
  S: 10,
  T: 12,
  U: 28,
  V: 42,
  W: 58,
  X: 58,
  Y: 58,
};
Object.entries(widths).forEach(([col, width]) => {
  leads.getRange(`${col}:${col}`).format.columnWidth = width;
});
leads.getRange(`A2:${lastCol}${rowCount}`).format = {
  font: { color: "#111827" },
  wrapText: true,
};
leads.getRange(`A2:${lastCol}${rowCount}`).format.rowHeightPx = 54;
leads.getRange(`B2:B${rowCount}`).format.numberFormat = "0";
leads.getRange(`P2:P${rowCount}`).format.numberFormat = "#,##0";
leads.getRange(`S2:S${rowCount}`).format.numberFormat = "0.00";
leads.getRange(`T2:T${rowCount}`).format.numberFormat = "#,##0";

if (rowCount > 1) {
  leads.getRange(`A2:A${rowCount}`).conditionalFormats.add("containsText", {
    text: "high",
    format: { fill: "#DCFCE7", font: { bold: true, color: "#166534" } },
  });
  leads.getRange(`A2:A${rowCount}`).conditionalFormats.add("containsText", {
    text: "medium",
    format: { fill: "#FEF3C7", font: { bold: true, color: "#92400E" } },
  });
  leads.getRange(`B2:B${rowCount}`).conditionalFormats.add("colorScale", {
    thresholds: ["min", "50%", "max"],
    colors: ["#FEE2E2", "#FEF3C7", "#DCFCE7"],
  });
}

const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(outputXlsx);

console.log(JSON.stringify({
  sourceRows: sourceRows.length,
  socialRows: socialRows.length,
  outputCsv,
  outputXlsx,
  topTypes,
}, null, 2));
