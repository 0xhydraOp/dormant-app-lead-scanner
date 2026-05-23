import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const root = process.cwd();
const outputRoot = path.join(root, "output");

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

function sanitizeTableName(filePath) {
  const base = path.basename(filePath, ".csv").replace(/[^A-Za-z0-9_]/g, "_");
  const name = `tbl_${base}`.slice(0, 240);
  return /^[A-Za-z_]/.test(name) ? name : `tbl_${name}`;
}

function estimateWidths(rows, maxCols) {
  const widths = [];
  for (let col = 0; col < maxCols; col += 1) {
    let maxLen = 8;
    for (let row = 0; row < Math.min(rows.length, 250); row += 1) {
      const value = rows[row]?.[col] ?? "";
      const len = String(value).length;
      if (len > maxLen) maxLen = len;
    }
    widths[col] = Math.max(10, Math.min(42, Math.ceil(maxLen * 1.1)));
  }
  return widths;
}

async function findCsvFiles(dir) {
  const entries = await fs.readdir(dir, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      files.push(...(await findCsvFiles(full)));
    } else if (entry.isFile() && entry.name.toLowerCase().endsWith(".csv")) {
      files.push(full);
    }
  }
  return files.sort();
}

async function convertCsv(csvPath) {
  const csvText = await fs.readFile(csvPath, "utf8");
  const rows = parseCsvRows(csvText);
  const rowCount = rows.length;
  const colCount = Math.max(...rows.map((row) => row.length), 1);
  const lastCol = columnLetter(colCount - 1);
  const dataRange = `A1:${lastCol}${Math.max(rowCount, 1)}`;
  const workbook = await Workbook.fromCSV(csvText, { sheetName: "Data" });
  const sheet = workbook.worksheets.getItem("Data");
  sheet.showGridLines = false;
  sheet.freezePanes.freezeRows(1);

  if (rowCount > 0) {
    const header = sheet.getRange(`A1:${lastCol}1`);
    header.format = {
      fill: "#164E63",
      font: { bold: true, color: "#FFFFFF" },
      wrapText: true,
    };
    header.format.rowHeightPx = 34;

    const used = sheet.getRange(dataRange);
    used.format = {
      font: { color: "#111827" },
      wrapText: false,
    };

    const table = sheet.tables.add(dataRange, true, sanitizeTableName(csvPath));
    table.style = "TableStyleMedium2";
    table.showFilterButton = true;
    table.showBandedRows = true;

    const widths = estimateWidths(rows, colCount);
    widths.forEach((width, index) => {
      sheet.getRange(`${columnLetter(index)}:${columnLetter(index)}`).format.columnWidth = width;
    });
  }

  const summary = workbook.worksheets.add("Summary");
  summary.showGridLines = false;
  summary.getRange("A1:D1").merge();
  summary.getRange("A1").values = [["CSV to Excel Copy"]];
  summary.getRange("A1").format = {
    fill: "#164E63",
    font: { bold: true, color: "#FFFFFF", size: 16 },
  };
  summary.getRange("A3:B9").values = [
    ["Source CSV", path.relative(root, csvPath)],
    ["Generated Rows", Math.max(rowCount - 1, 0)],
    ["Columns", colCount],
    ["Excel Sheet", "Data"],
    ["Formatting", "Table style, filters, frozen header, readable widths"],
    ["CSV Preserved", "Yes"],
    ["Generated At", new Date().toISOString()],
  ];
  summary.getRange("A3:A9").format = {
    fill: "#E0F2FE",
    font: { bold: true, color: "#0F172A" },
  };
  summary.getRange("A3:B9").format.wrapText = true;
  summary.getRange("A:A").format.columnWidth = 24;
  summary.getRange("B:B").format.columnWidth = 70;

  const outputPath = csvPath.replace(/\.csv$/i, ".xlsx");
  const exported = await SpreadsheetFile.exportXlsx(workbook);
  await exported.save(outputPath);
  return { csvPath, outputPath, rowCount, colCount };
}

const csvFiles = await findCsvFiles(outputRoot);
const results = [];
for (const csvPath of csvFiles) {
  results.push(await convertCsv(csvPath));
}

console.log(JSON.stringify(results, null, 2));
