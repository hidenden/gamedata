/**
 * game_annotation スプレッドシート用 Google Apps Script
 *
 * 運用:
 * - このファイルの内容をスプレッドシートの「拡張機能 → Apps Script」へ貼り付けて保存する。
 * - 参照設計: docs/design/annotation_workflow.md
 */

const MASTER_SHEET_NAME = 'game_annotation';
const CANDIDATES_SHEET_NAME = 'candidates';
const MASTER_COLS = 6; // date, hw, note, level, desc, keywords
const CANDIDATE_DATA_COLS = 8; // date, hw, note, level, desc, keywords, pub, URL
const LEVEL_YEARLY_LIMITS = { 1: 1, 2: 2, 3: 3, 4: 6 }; // level 5 は制限なし
const UNICODE_HYPHENS_RE = /[‐‑‒–—−]/g;

/**
 * スプレッドシートを開いたときにカスタムメニューを追加する。
 */
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('アノテーション')
    .addItem('候補をマージ＆ソート', 'mergeCandidates')
    .addItem('レベル密度チェック（警告）', 'checkLevelDensity')
    .addSeparator()
    .addItem('candidates を全クリア', 'clearCandidates')
    .addToUi();
}

/**
 * 日付値を 'YYYY-MM-DD' 形式の実在日付文字列へ正規化する。
 * 無効な場合は空文字 '' を返す。
 *
 * タイムゾーン変換による日付ずれおよび getSpreadsheetTimeZone() / Utilities.formatDate()
 * 起因の例外を避けるため、純粋な JS 処理で正規化する。
 *
 * @param {*} val セル値（通常は getDisplayValues() の文字列）
 * @returns {string}
 */
function normalizeDateStr_(val) {
  let str = '';
  if (val instanceof Date && !isNaN(val.getTime())) {
    const y = String(val.getFullYear());
    const m = String(val.getMonth() + 1).padStart(2, '0');
    const d = String(val.getDate()).padStart(2, '0');
    str = `${y}-${m}-${d}`;
  } else if (val != null) {
    str = String(val).replace(UNICODE_HYPHENS_RE, '-').trim();
  }
  const match = str.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$/);
  if (!match) {
    return '';
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const utc = new Date(Date.UTC(year, month - 1, day));
  if (
    utc.getUTCFullYear() !== year ||
    utc.getUTCMonth() !== month - 1 ||
    utc.getUTCDate() !== day
  ) {
    return '';
  }
  return `${match[1]}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

/**
 * 比較用にテキストを NFKC 正規化・トリム・小文字化する。
 *
 * @param {*} val セル値
 * @returns {string}
 */
function normalizeKeyText_(val) {
  return String(val == null ? '' : val).normalize('NFKC').trim().toLowerCase();
}

/**
 * level 値を厳密に整数として解釈する。空欄または整数以外は null を返す。
 *
 * @param {*} val セル値
 * @returns {number|null}
 */
function parseLevel_(val) {
  if (val == null || val === '') {
    return null;
  }
  if (typeof val === 'number') {
    return Number.isInteger(val) ? val : null;
  }
  const trimmed = String(val).trim();
  if (!/^-?\d+$/.test(trimmed)) {
    return null;
  }
  return Number(trimmed);
}

/**
 * 文字列値を安全にトリムする。
 *
 * @param {*} val セル値
 * @returns {string}
 */
function trimText_(val) {
  return val == null ? '' : String(val).trim();
}

/**
 * note / desc のいずれかが非空で一致すれば同一タイトルと判定する。
 *
 * @param {string} aNote 正規化済み note
 * @param {string} aDesc 正規化済み desc
 * @param {string} bNote 正規化済み note
 * @param {string} bDesc 正規化済み desc
 * @returns {boolean}
 */
function titlesMatch_(aNote, aDesc, bNote, bDesc) {
  if (aNote && bNote && aNote === bNote) return true;
  if (aDesc && bDesc && aDesc === bDesc) return true;
  if (aDesc && bNote && aDesc === bNote) return true;
  if (aNote && bDesc && aNote === bDesc) return true;
  return false;
}

/**
 * (hw, year, level) ごとの件数を数え、上限超過の警告文配列を返す。
 * scopeSet が渡された場合はその `${hw}::${year}` のみ対象にする。
 *
 * @param {Array<Object>} records { dateStr, hw, level } の配列
 * @param {Set<string>|null} scopeSet 絞り込み対象の `${hw}::${year}` 集合
 * @returns {Array<string>}
 */
function collectDensityWarnings_(records, scopeSet) {
  const counts = {};
  for (let i = 0; i < records.length; i++) {
    const rec = records[i];
    if (!rec.dateStr || !rec.hw || rec.level == null) continue;
    if (!(rec.level in LEVEL_YEARLY_LIMITS)) continue;
    const year = rec.dateStr.slice(0, 4);
    const scopeKey = `${rec.hw}::${year}`;
    if (scopeSet && !scopeSet.has(scopeKey)) continue;
    const key = `${rec.hw}::${year}::${rec.level}`;
    counts[key] = (counts[key] || 0) + 1;
  }

  const warnings = [];
  const keys = Object.keys(counts).sort();
  for (let i = 0; i < keys.length; i++) {
    const key = keys[i];
    const parts = key.split('::');
    const hw = parts[0];
    const year = parts[1];
    const level = Number(parts[2]);
    const count = counts[key];
    const limit = LEVEL_YEARLY_LIMITS[level];
    if (count > limit) {
      warnings.push(`${hw} ${year}年 level ${level}: ${count}件（上限${limit}件）`);
    }
  }
  return warnings;
}

/**
 * candidates タブで level が 1〜5 の行を game_annotation へマージ＆ソートする。
 * - 完全重複（同 date・hw・タイトル一致）はスキップ
 * - 発売日変更（同 hw・タイトル一致で date 違い）は確認ダイアログ後に既存行を更新
 * - 新規行はマスター6列を追記
 * - 処理した採用行のみ candidates から削除し、未採用行（6/7 等）は残す
 */
function mergeCandidates() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const ui = SpreadsheetApp.getUi();

  const masterSheet = ss.getSheetByName(MASTER_SHEET_NAME);
  const candSheet = ss.getSheetByName(CANDIDATES_SHEET_NAME);
  if (!masterSheet || !candSheet) {
    ui.alert('エラー', `シート "${MASTER_SHEET_NAME}" または "${CANDIDATES_SHEET_NAME}" が見つかりません。`, ui.ButtonSet.OK);
    return;
  }

  const candLastRow = candSheet.getLastRow();
  if (candLastRow < 2) {
    ui.alert('候補をマージ＆ソート', 'candidates タブに処理対象のデータ行がありません。', ui.ButtonSet.OK);
    return;
  }

  const masterLastRow = masterSheet.getLastRow();
  const masterValues =
    masterLastRow >= 2
      ? masterSheet.getRange(2, 1, masterLastRow - 1, MASTER_COLS).getDisplayValues()
      : [];

  // 既存マスター行を正規化して保持
  const masterRows = masterValues
    .filter((row) => row.some((v) => v !== '' && v != null))
    .map((row) => {
      const dateStr = normalizeDateStr_(row[0]);
      const hw = trimText_(row[1]);
      const note = trimText_(row[2]);
      const level = parseLevel_(row[3]);
      const desc = trimText_(row[4]);
      const keywords = trimText_(row[5]);
      return {
        dateStr: dateStr,
        rawDate: row[0],
        hw: hw,
        note: note,
        level: level != null ? level : row[3],
        desc: desc,
        keywords: keywords,
        nNote: normalizeKeyText_(note),
        nDesc: normalizeKeyText_(desc),
      };
    });

  const candValues = candSheet.getRange(2, 1, candLastRow - 1, CANDIDATE_DATA_COLS).getDisplayValues();

  const rowsToAppend = [];
  const dateUpdates = [];
  const rowsToDelete = []; // 1-indexed sheet row numbers
  const invalidRows = [];
  let skippedDupCount = 0;
  const affectedScopes = new Set();

  for (let i = 0; i < candValues.length; i++) {
    const row = candValues[i];
    const sheetRowNum = i + 2;
    if (row.every((v) => v === '' || v == null)) {
      continue;
    }

    const level = parseLevel_(row[3]);
    if (level == null || level < 1 || level > 5) {
      continue; // 未採用（6/7 等）は残す
    }

    const dateStr = normalizeDateStr_(row[0]);
    const hw = trimText_(row[1]);
    const note = trimText_(row[2]);
    const desc = trimText_(row[4]);
    const keywords = trimText_(row[5]);

    const errors = [];
    if (!dateStr) errors.push('date不正');
    if (!hw) errors.push('hw空');
    if (!note) errors.push('note空');
    if (errors.length > 0) {
      invalidRows.push(`行${sheetRowNum} (${note || '無題'}): ${errors.join(', ')}`);
      continue; // 不正行は削除せず残す
    }

    const nNote = normalizeKeyText_(note);
    const nDesc = normalizeKeyText_(desc);

    // 同一 hw + タイトル一致行を探索（完全重複を優先）
    let exactMatchIdx = -1;
    let dateDiffMatchIdx = -1;
    for (let j = 0; j < masterRows.length; j++) {
      const m = masterRows[j];
      if (m.hw !== hw) continue;
      if (!titlesMatch_(nNote, nDesc, m.nNote, m.nDesc)) continue;
      if (m.dateStr === dateStr) {
        exactMatchIdx = j;
        break;
      }
      if (dateDiffMatchIdx === -1) {
        dateDiffMatchIdx = j;
      }
    }

    if (exactMatchIdx !== -1) {
      skippedDupCount++;
      rowsToDelete.push(sheetRowNum);
      continue;
    }

    if (dateDiffMatchIdx !== -1) {
      const target = masterRows[dateDiffMatchIdx];
      dateUpdates.push({
        masterIdx: dateDiffMatchIdx,
        hw: hw,
        note: target.note || note,
        oldDate: target.dateStr,
        newDate: dateStr,
        newLevel: level,
        candDesc: desc,
        candKeywords: keywords,
      });
      rowsToDelete.push(sheetRowNum);
      affectedScopes.add(`${hw}::${dateStr.slice(0, 4)}`);
      if (target.dateStr) {
        affectedScopes.add(`${hw}::${target.dateStr.slice(0, 4)}`);
      }
      continue;
    }

    rowsToAppend.push({
      dateStr: dateStr,
      rawDate: dateStr,
      hw: hw,
      note: note,
      level: level,
      desc: desc,
      keywords: keywords,
      nNote: nNote,
      nDesc: nDesc,
    });
    rowsToDelete.push(sheetRowNum);
    affectedScopes.add(`${hw}::${dateStr.slice(0, 4)}`);
  }

  if (rowsToDelete.length === 0 && invalidRows.length === 0) {
    ui.alert('候補をマージ＆ソート', '採用対象（level 1〜5）の行はありませんでした。', ui.ButtonSet.OK);
    return;
  }

  // 発売日変更がある場合は確認ダイアログを表示
  if (dateUpdates.length > 0) {
    const previewLines = dateUpdates.map(
      (u) => `・${u.hw} / ${u.note}: ${u.oldDate} → ${u.newDate}`
    );
    const resp = ui.alert(
      '発売日変更の確認',
      `以下の既存行の日付・レベルを更新します。よろしいですか？\n\n${previewLines.join('\n')}`,
      ui.ButtonSet.OK_CANCEL
    );
    if (resp !== ui.Button.OK) {
      ui.alert('キャンセル', 'マージ処理を中止しました。シートは変更されていません。', ui.ButtonSet.OK);
      return;
    }
  }

  // 既存行の発売日変更を反映
  for (let i = 0; i < dateUpdates.length; i++) {
    const u = dateUpdates[i];
    const target = masterRows[u.masterIdx];
    target.dateStr = u.newDate;
    target.rawDate = u.newDate;
    target.level = u.newLevel;
    if (!target.desc && u.candDesc) {
      target.desc = u.candDesc;
      target.nDesc = normalizeKeyText_(u.candDesc);
    }
    if (!target.keywords && u.candKeywords) {
      target.keywords = u.candKeywords;
    }
  }

  // 新規行を追加し、date 昇順で安定ソート
  const merged = masterRows.concat(rowsToAppend);
  if (rowsToAppend.length > 0 || dateUpdates.length > 0) {
    const indexed = merged.map((rec, idx) => ({ rec: rec, idx: idx }));
    indexed.sort((a, b) => {
      const da = a.rec.dateStr || '9999-99-99';
      const db = b.rec.dateStr || '9999-99-99';
      const cmp = da.localeCompare(db);
      return cmp !== 0 ? cmp : a.idx - b.idx;
    });

    const outValues = indexed.map(({ rec }) => [
      rec.dateStr || rec.rawDate,
      rec.hw,
      rec.note,
      rec.level,
      rec.desc,
      rec.keywords,
    ]);

    const writeRange = masterSheet.getRange(2, 1, outValues.length, MASTER_COLS);
    writeRange.setValues(outValues);
    masterSheet.getRange(2, 1, outValues.length, 1).setNumberFormat('yyyy-mm-dd');
  }

  // 処理済み候補行を下から削除（非固定行が0になる場合は clearContent で回避）
  rowsToDelete.sort((a, b) => b - a);
  const frozenRows = candSheet.getFrozenRows();
  for (let i = 0; i < rowsToDelete.length; i++) {
    const rowIdx = rowsToDelete[i];
    if (candSheet.getMaxRows() - frozenRows <= 1) {
      candSheet.getRange(rowIdx, 1, 1, CANDIDATE_DATA_COLS).clearContent();
    } else {
      candSheet.deleteRow(rowIdx);
    }
  }

  // サマリと影響年の密度警告を表示
  const lines = [
    `新規追記: ${rowsToAppend.length} 件`,
    `発売日更新: ${dateUpdates.length} 件`,
    `完全重複スキップ: ${skippedDupCount} 件`,
  ];
  if (invalidRows.length > 0) {
    lines.push(`入力不正のため残置: ${invalidRows.length} 件`);
    lines.push(...invalidRows.map((s) => `  - ${s}`));
  }

  if (affectedScopes.size > 0) {
    const densityWarnings = collectDensityWarnings_(
      merged.map((r) => ({ dateStr: r.dateStr, hw: r.hw, level: parseLevel_(r.level) })),
      affectedScopes
    );
    if (densityWarnings.length > 0) {
      lines.push('');
      lines.push('【レベル密度警告（反映済み・ブロックなし）】');
      lines.push(...densityWarnings.map((w) => `  ・${w}`));
    }
  }

  ui.alert('マージ＆ソート完了', lines.join('\n'), ui.ButtonSet.OK);
}

/**
 * game_annotation タブの構造異常と機種×年ごとのレベル密度をチェックし、警告を表示する。
 */
function checkLevelDensity() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const ui = SpreadsheetApp.getUi();

  const masterSheet = ss.getSheetByName(MASTER_SHEET_NAME);
  if (!masterSheet) {
    ui.alert('エラー', `シート "${MASTER_SHEET_NAME}" が見つかりません。`, ui.ButtonSet.OK);
    return;
  }

  const lastRow = masterSheet.getLastRow();
  if (lastRow < 2) {
    ui.alert('レベル密度チェック', 'データ行がありません。', ui.ButtonSet.OK);
    return;
  }

  const values = masterSheet.getRange(2, 1, lastRow - 1, MASTER_COLS).getDisplayValues();
  const structuralWarnings = [];
  const records = [];
  const seenExact = new Set();

  for (let i = 0; i < values.length; i++) {
    const row = values[i];
    if (row.every((v) => v === '' || v == null)) {
      continue;
    }
    const rowNum = i + 2;
    const dateStr = normalizeDateStr_(row[0]);
    const hw = trimText_(row[1]);
    const note = trimText_(row[2]);
    const level = parseLevel_(row[3]);

    if (!dateStr) structuralWarnings.push(`行${rowNum}: 日付が不正です (${row[0]})`);
    if (!hw) structuralWarnings.push(`行${rowNum}: hw が空です`);
    if (!note) structuralWarnings.push(`行${rowNum}: note が空です`);
    if (level == null || level < 1 || level > 5) {
      structuralWarnings.push(`行${rowNum}: level が 1〜5 ではありません (${row[3]})`);
    }

    if (dateStr && hw && note) {
      const exactKey = `${dateStr}::${hw}::${note}`;
      if (seenExact.has(exactKey)) {
        structuralWarnings.push(`行${rowNum}: 完全重複 (${dateStr}, ${hw}, ${note})`);
      } else {
        seenExact.add(exactKey);
      }
    }

    records.push({ dateStr: dateStr, hw: hw, level: level });
  }

  const densityWarnings = collectDensityWarnings_(records, null);

  if (structuralWarnings.length === 0 && densityWarnings.length === 0) {
    ui.alert('レベル密度チェック', '警告はありませんでした。', ui.ButtonSet.OK);
    return;
  }

  const sections = [];
  if (structuralWarnings.length > 0) {
    sections.push(`【構造警告: ${structuralWarnings.length}件】`);
    sections.push(...structuralWarnings.map((w) => `  ・${w}`));
  }
  if (densityWarnings.length > 0) {
    if (sections.length > 0) sections.push('');
    sections.push(`【レベル密度警告: ${densityWarnings.length}件（L1:1 / L2:2 / L3:3 / L4:6 / L5:制限なし）】`);
    sections.push(...densityWarnings.map((w) => `  ・${w}`));
  }

  ui.alert('レベル密度チェック（警告のみ）', sections.join('\n'), ui.ButtonSet.OK);
}

/**
 * candidates タブのデータ行（A2:H）を一括クリアする。ヘッダー行と I 列数式は保持する。
 */
function clearCandidates() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const ui = SpreadsheetApp.getUi();

  const candSheet = ss.getSheetByName(CANDIDATES_SHEET_NAME);
  if (!candSheet) {
    ui.alert('エラー', `シート "${CANDIDATES_SHEET_NAME}" が見つかりません。`, ui.ButtonSet.OK);
    return;
  }

  const lastRow = candSheet.getLastRow();
  if (lastRow < 2) {
    ui.alert('candidates を全クリア', 'クリア対象のデータ行はありません。', ui.ButtonSet.OK);
    return;
  }

  const resp = ui.alert(
    'candidates を全クリア',
    `candidates タブの A2:H${lastRow} をクリアします（ヘッダー行と I 列の数式は保持）。よろしいですか？`,
    ui.ButtonSet.OK_CANCEL
  );
  if (resp !== ui.Button.OK) {
    return;
  }

  candSheet.getRange(2, 1, lastRow - 1, CANDIDATE_DATA_COLS).clearContent();
  ui.alert('candidates を全クリア', `A2:H${lastRow} をクリアしました。`, ui.ButtonSet.OK);
}
