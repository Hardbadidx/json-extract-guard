/* JSON Extract Guard, browser version.
   A line-by-line mirror of the Python package (extractguard/*.py). tests/test_js_parity.py checks
   that both give identical output on every dev and held-out document. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.ExtractGuard = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // ---------------------------------------------------------------- parse.py
  const MONTHS = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };
  const AMOUNT_SRC = "\\d{1,3}(?:[.,' ]\\d{3})+(?:[.,]\\d{1,2})?|\\d+(?:[.,]\\d{1,2})?";
  const EMAIL_SRC = "[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}";

  function parseAmount(s) {
    if (s === null || s === undefined) return null;
    const m = new RegExp(AMOUNT_SRC).exec(String(s));
    if (!m) return null;
    const tok = m[0].replace(/'/g, "").replace(/ /g, "");
    const lastDot = tok.lastIndexOf("."), lastComma = tok.lastIndexOf(",");
    let dec;
    if (lastDot >= 0 && lastComma >= 0) dec = lastDot > lastComma ? "." : ",";
    else if (lastComma >= 0) dec = tok.length - lastComma - 1 <= 2 ? "," : null;
    else if (lastDot >= 0) dec = tok.length - lastDot - 1 <= 2 ? "." : null;
    else dec = null;
    if (dec === null) return parseFloat(tok.replace(/[.,]/g, ""));
    const i = tok.lastIndexOf(dec);
    const whole = tok.slice(0, i).replace(/[.,]/g, ""), frac = tok.slice(i + 1);
    return parseFloat(whole + "." + frac);
  }

  function moneyTokens(s) {
    const out = [], t = String(s), rx = new RegExp(AMOUNT_SRC, "g");
    let m;
    while ((m = rx.exec(t)) !== null) {
      const rest = t.slice(m.index + m[0].length).replace(/^ +/, "");
      if (!rest.startsWith("%")) out.push(m[0]);
    }
    return out;
  }

  function validYmd(y, m, d) {
    if (y < 1900 || y > 2100 || m < 1 || m > 12 || d < 1) return false;
    const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
    const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    return d <= days[m - 1];
  }
  const p2 = (n) => String(n).padStart(2, "0");
  function iso(y, m, d) { return validYmd(y, m, d) ? String(y).padStart(4, "0") + "-" + p2(m) + "-" + p2(d) : null; }
  const year4 = (y) => (y < 100 ? y + 2000 : y);

  function parseDate(s, monthFirst) {
    if (s === null || s === undefined) return null;
    const t = String(s).trim();
    let m = /(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})/.exec(t);
    if (m) return iso(+m[1], +m[2], +m[3]);
    m = /(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})/.exec(t);
    if (m) {
      const a = +m[1], b = +m[2], y = year4(+m[3]);
      if (a > 12) return iso(y, b, a);
      if (b > 12) return iso(y, a, b);
      return monthFirst ? iso(y, a, b) : iso(y, b, a);
    }
    m = /(\d{1,2})(?:st|nd|rd|th)?[\s-]+(?:of\s+)?([A-Za-z]{3,9})\.?,?[\s-]+(\d{2,4})/.exec(t);
    if (m && MONTHS[m[2].slice(0, 3).toLowerCase()]) return iso(year4(+m[3]), MONTHS[m[2].slice(0, 3).toLowerCase()], +m[1]);
    m = /([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})/.exec(t);
    if (m && MONTHS[m[1].slice(0, 3).toLowerCase()]) return iso(+m[3], MONTHS[m[1].slice(0, 3).toLowerCase()], +m[2]);
    return null;
  }

  function isAmbiguousNumericDate(s) {
    if (s === null || s === undefined) return false;
    const m = /(?:^|[^\d])(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})/.exec(String(s));
    return !!m && +m[1] <= 12 && +m[2] <= 12 && m[1] !== m[2];
  }

  function addDays(isoDate, n) {
    let y = +isoDate.slice(0, 4), m = +isoDate.slice(5, 7), d = +isoDate.slice(8, 10);
    for (let i = 0; i < n; i++) {
      d += 1;
      if (!validYmd(y, m, d)) { d = 1; m += 1; if (m > 12) { m = 1; y += 1; } }
    }
    return iso(y, m, d);
  }

  function cleanEmail(s) {
    if (s === null || s === undefined) return null;
    let t = String(s).trim().toLowerCase();
    if (t.indexOf("@") < 0) t = t.replace(/\s*[\[(]?\s*\bat\b\s*[\])]?\s*/, "@");
    t = t.replace(/\s*[\[(]?\s*\bdot\b\s*[\])]?\s*/g, ".");
    const m = new RegExp(EMAIL_SRC).exec(t);
    if (!m) return null;
    return m[0].replace(/^\.+|\.+$/g, "");
  }

  // ---------------------------------------------------------------- schema.py
  const CURRENCIES = ["MYR", "USD", "EUR", "GBP", "SGD", "INR"];
  const CATEGORIES = ["delivery", "damaged", "billing", "account", "other"];
  const ACTIONS = ["refund", "replacement", "cancel", "information", "none"];
  const URGENCY = ["low", "normal", "high"];
  const DATE = { type: "string", format: "date" };
  const MONEYS = { type: "number", minimum: 0 };
  const INVOICE_SCHEMA = {
    title: "invoice", type: "object",
    required: ["invoice_number", "invoice_date", "due_date", "vendor_name", "bill_to_email", "currency", "subtotal", "tax", "total"],
    properties: {
      invoice_number: { type: "string", pattern: "^[A-Z0-9][A-Z0-9/-]{2,19}$" },
      invoice_date: DATE, due_date: DATE,
      vendor_name: { type: "string", minLength: 2 },
      bill_to_email: { type: "string", format: "email" },
      currency: { type: "string", enum: CURRENCIES },
      subtotal: MONEYS, tax: MONEYS, total: MONEYS,
    },
    additionalProperties: false,
  };
  const SUPPORT_SCHEMA = {
    title: "support_email", type: "object",
    required: ["customer_name", "customer_email", "order_id", "category", "requested_action", "urgency"],
    properties: {
      customer_name: { type: "string", minLength: 2 },
      customer_email: { type: "string", format: "email" },
      order_id: { type: ["string", "null"], pattern: "^ORD-[0-9]{6}$" },
      category: { type: "string", enum: CATEGORIES },
      requested_action: { type: "string", enum: ACTIONS },
      urgency: { type: "string", enum: URGENCY },
    },
    additionalProperties: false,
  };
  const SCHEMAS = { invoice: INVOICE_SCHEMA, support_email: SUPPORT_SCHEMA };
  const FORMATS = { date: /^\d{4}-\d{2}-\d{2}$/, email: /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/ };

  function typeOk(v, t) {
    if (t === "string") return typeof v === "string";
    if (t === "number") return typeof v === "number";
    if (t === "null") return v === null;
    return false;
  }

  function validate(obj, schema) {
    const errors = [];
    const err = (field, code, message) => errors.push({ field: field, code: code, message: message });
    for (const k of Object.keys(obj)) {
      if (!(k in schema.properties) && schema.additionalProperties === false) err(k, "extra", "unexpected field");
    }
    for (const k of schema.required) {
      const spec = schema.properties[k];
      const types = Array.isArray(spec.type) ? spec.type : [spec.type];
      const v = obj[k] === undefined ? null : obj[k];
      if (!(k in obj) || (v === null && types.indexOf("null") < 0)) { err(k, "missing", "required field is missing"); continue; }
      if (!types.some((t) => typeOk(v, t))) { err(k, "type", "expected " + types.join(" or ")); continue; }
      if (v === null) continue;
      if (spec.enum && spec.enum.indexOf(v) < 0) err(k, "enum", "not one of " + spec.enum.join(", "));
      if (spec.pattern && !new RegExp(spec.pattern).test(v)) err(k, "pattern", "does not match " + spec.pattern);
      if (spec.format && !FORMATS[spec.format].test(v)) err(k, "format", "not a valid " + spec.format);
      if (spec.format === "date" && FORMATS.date.test(v)) {
        if (!validYmd(+v.slice(0, 4), +v.slice(5, 7), +v.slice(8, 10))) err(k, "format", "not a real calendar date");
      }
      if (spec.minLength !== undefined && v.trim().length < spec.minLength) err(k, "minLength", "too short");
      if (spec.minimum !== undefined && v < spec.minimum) err(k, "minimum", "below " + spec.minimum);
    }
    return errors;
  }

  function businessRules(obj, kind) {
    const errors = [];
    if (kind === "invoice") {
      const s = obj.subtotal, t = obj.tax, tot = obj.total;
      if ([s, t, tot].every((x) => typeOk(x, "number")) && Math.abs(s + t - tot) > 0.011)
        errors.push({ field: "total", code: "sum", message: "subtotal + tax != total" });
      const a = obj.invoice_date, b = obj.due_date;
      if (typeof a === "string" && typeof b === "string" && FORMATS.date.test(a) && FORMATS.date.test(b) && b < a)
        errors.push({ field: "due_date", code: "order", message: "due date is before invoice date" });
    }
    return errors;
  }
  const check = (obj, kind) => validate(obj, SCHEMAS[kind]).concat(businessRules(obj, kind));

  // ---------------------------------------------------------------- extract.py
  const MONEY = "(?:[A-Z]{3}\\s?|RM\\s?|S\\$\\s?|\\$\\s?|€\\s?|£\\s?|₹\\s?|Rs\\.?\\s?)?\\d[\\d.,' ]*\\d(?:\\s?[A-Z]{3}\\b)?|(?:[A-Z]{3}\\s?|RM\\s?|S\\$|\\$|€|£|₹)\\d";
  const SIGNOFF = /^(?:thanks|thank you|regards|kind regards|best regards|best|cheers|sincerely|warm regards|many thanks)[,!.]?$/i;
  const NAME_RE = /^[A-Z][a-zA-Z'-]+(?: [A-Z][a-zA-Z'-]+){1,3}$/;

  const linesOf = (text) => text.split("\n").map((ln) => ln.trim());

  function labelled(lines, labelRe, skipRe, money) {
    const rx = new RegExp("^(?:" + labelRe + ")\\s*[:#.\\-]?\\s*(.*)$", "i");
    const skip = skipRe ? new RegExp(skipRe, "i") : null;
    for (const ln of lines) {
      if (skip && skip.test(ln)) continue;
      const m = rx.exec(ln);
      if (m && m[1].trim() && (!money || moneyTokens(m[1]).length)) return m[1].trim();
    }
    return null;
  }

  function first(pattern, text, flags) {
    const m = new RegExp(pattern, flags || "").exec(text);
    return m ? m[1].trim() : null;
  }

  function fromHeader(lines) {
    for (const ln of lines) {
      const m = /^from:\s*(.*)$/i.exec(ln);
      if (m) {
        const v = m[1];
        const em = new RegExp(EMAIL_SRC).exec(v);
        const name = v.indexOf("<") >= 0 ? v.slice(0, v.indexOf("<")).trim().replace(/^"+|"+$/g, "") : null;
        return [name || null, em ? em[0] : null];
      }
    }
    return [null, null];
  }

  const CURRENCY_TOKENS = "\\b(?:MYR|USD|EUR|GBP|SGD|INR|AUD|JPY|CNY)\\b|S\\$|US\\$|\\bRM(?=\\s?\\d)|\\bRs\\.?(?=\\s?\\d)|€|£|₹|\\$";
  function currencyToken(s) {
    const m = new RegExp(CURRENCY_TOKENS).exec(s);
    return m ? m[0] : null;
  }

  function extractInvoice(text) {
    const lines = linesOf(text);
    const raw = {};
    raw.invoice_number =
      first("(?:invoice\\s*(?:no\\.?|number|num\\.?|#)|inv\\.?\\s*(?:no\\.?|#))\\s*[:#.]?\\s*([A-Za-z0-9][A-Za-z0-9/-]*\\d[A-Za-z0-9/-]*)", text, "i") ||
      first("\\b[Ii]nvoice\\s+([A-Z]{2,}[-/]?\\d[A-Za-z0-9/-]*)", text);
    raw.invoice_date = labelled(lines, "invoice date|date of issue|issue date|invoice dated|date") ||
      first("\\bdated\\s+([A-Za-z0-9 ,./-]{6,22}?\\d{4})", text, "i");
    raw.due_date = labelled(lines, "due date|payment due|due by|due on|due") ||
      first("\\bdue (?:by|on)\\s+([A-Za-z0-9 ,./-]{6,22}?\\d{4})", text, "i");
    const name = fromHeader(lines)[0];
    if (name) raw.vendor_name = name;
    else raw.vendor_name = labelled(lines, "vendor|seller|supplier") ||
      (lines.find((ln) => ln && !/^(?:tax\s+)?invoice$|^(?:from|to|subject):/i.test(ln)) || null);
    raw.bill_to_email = null;
    const rx = /^(?:bill(?:ed)? to|customer|sold to|to)\b/i;
    for (let i = 0; i < lines.length; i++) {
      if (rx.test(lines[i])) {
        for (const nxt of lines.slice(i, i + 4)) {
          const m = new RegExp(EMAIL_SRC).exec(nxt);
          if (m) { raw.bill_to_email = m[0]; break; }
        }
        if (raw.bill_to_email) break;
      }
    }
    const taxSkip = "^(?:tax|vat|gst|sst)\\s*(?:id|invoice|no\\b|reg|number)";
    raw.subtotal = labelled(lines, "sub[\\s-]?total|net amount|net total|amount before tax", null, true) ||
      first("sub-?total (?:is|of)\\s+(" + MONEY + ")", text, "i");
    raw.tax = labelled(lines, "sales tax|service tax|tax|vat|gst|sst", taxSkip, true) ||
      first("\\bplus\\s+(?:[A-Za-z ]{2,14}?\\s+)?of\\s+(" + MONEY + ")", text);
    raw.total = labelled(lines, "grand total|total due|total amount|amount due|balance due|amount payable|total(?!\\s*items)", null, true) ||
      first("\\btotal (?:due |payable |amount )?(?:is|of)\\s+(" + MONEY + ")", text, "i");
    raw.currency = currencyToken(raw.total || raw.subtotal || "") || labelled(lines, "currency");
    return raw;
  }

  const CATEGORY_RULES = [
    ["damaged", "broken|cracked|damaged|chipped|faulty|defective|stopped working|smashed"],
    ["billing", "charged|invoice|overcharg|payment|billing|card"],
    ["account", "log ?in|password|account is locked|sign in|locked out"],
    ["delivery", "deliver|parcel|tracking|courier|arrived|shipping|package"],
  ];
  const ACTION_RULES = [["cancel", "cancel"], ["refund", "refund|money back"], ["replacement", "replace|new one"],
    ["information", "tell me|let me know|status|\\?"]];
  const LOW = "no rush|whenever|not urgent|no hurry";
  const HIGH = "urgent|asap|as soon as possible|immediately|by tomorrow|today";

  function classify(text, rules, dflt) {
    const t = text.toLowerCase();
    for (const [label, rx] of rules) if (new RegExp(rx).test(t)) return label;
    return dflt;
  }
  const bodyOf = (lines) => lines.filter((ln) => !/^(?:from|to|subject|name|email|order number):/i.test(ln)).join("\n");

  function signoffName(lines) {
    for (let i = 0; i < lines.length; i++) {
      const ln = lines[i];
      const m = /^[-–]\s*([A-Z].+)$/.exec(ln);
      if (m && NAME_RE.test(m[1].trim())) return m[1].trim();
      if (SIGNOFF.test(ln)) {
        for (const nxt of lines.slice(i + 1, i + 3)) if (NAME_RE.test(nxt)) return nxt;
      }
    }
    return null;
  }

  function extractSupport(text) {
    const lines = linesOf(text);
    const raw = {};
    const [hname, hmail] = fromHeader(lines);
    raw.customer_name = labelled(lines, "name") ||
      first("[Mm]y name is ([A-Z][a-zA-Z'-]+(?: [A-Z][a-zA-Z'-]+){0,3})", text) || signoffName(lines) || hname;
    raw.customer_email = hmail || labelled(lines, "e-?mail");
    raw.order_id = first("\\b(ORD[-\\s]?\\d{6})\\b", text, "i") ||
      first("order\\s*(?:#|number|no\\.?|num)\\s*[:.]?\\s*#?\\s*(\\d{6})\\b", text, "i");
    const body = bodyOf(lines);
    raw.category = classify(body, CATEGORY_RULES, "other");
    raw.requested_action = classify(body, ACTION_RULES, "none");
    const t = body.toLowerCase();
    raw.urgency = new RegExp(LOW).test(t) ? "low" : new RegExp(HIGH).test(t) ? "high" : "normal";
    return raw;
  }

  function detectKind(text) {
    const t = text.toLowerCase();
    const score = ["invoice", "subtotal", "total", "tax", "amount due", "bill to"].filter((w) => t.indexOf(w) >= 0).length;
    return score >= 2 ? "invoice" : "support_email";
  }
  const extract = (text, kind) => (kind === "invoice" ? extractInvoice(text) : extractSupport(text));

  // ---------------------------------------------------------------- coerce.py
  const SYMBOLS = { RM: "MYR", "S$": "SGD", "€": "EUR", "£": "GBP", "₹": "INR", Rs: "INR", "Rs.": "INR", $: "USD", "US$": "USD" };
  function lastAmount(s) {
    if (s === null || s === undefined) return null;
    const found = moneyTokens(s);
    return found.length ? parseAmount(found[found.length - 1]) : null;
  }
  function currencyCode(tok) {
    if (tok === null || tok === undefined) return null;
    const t = tok.trim();
    if (/^[A-Z]{3}$/.test(t)) return t;
    return t in SYMBOLS ? SYMBOLS[t] : t;
  }
  function coerce(raw, kind) {
    const out = {};
    if (kind === "invoice") {
      for (const k of ["invoice_number", "vendor_name", "bill_to_email"]) out[k] = raw[k] === undefined ? null : raw[k];
      out.currency = currencyCode(raw.currency);
      const us = out.currency === "USD";
      for (const k of ["invoice_date", "due_date"]) { const v = raw[k]; out[k] = parseDate(v, us) || (v === undefined ? null : v); }
      for (const k of ["subtotal", "tax", "total"]) out[k] = lastAmount(raw[k]);
    } else {
      for (const k of ["customer_name", "customer_email", "order_id", "category", "requested_action", "urgency"]) out[k] = raw[k] === undefined ? null : raw[k];
    }
    return out;
  }

  // ---------------------------------------------------------------- repair.py
  const MAX_ROUNDS = 3;
  const SERVICE_MAIL = /^(?:support|billing|accounts|noreply|no-reply|info|invoices?)@/i;
  const round2 = (x) => Math.round(x * 100) / 100;
  function docAmounts(text) {
    const out = [], rx = new RegExp(AMOUNT_SRC, "g");
    let m;
    while ((m = rx.exec(text)) !== null) out.push(parseAmount(m[0]));
    return out;
  }
  const near = (a, b) => a !== null && a !== undefined && b !== null && b !== undefined && Math.abs(a - b) <= 0.011;
  function emailsIn(text) {
    const out = [], rx = new RegExp(EMAIL_SRC, "g");
    let m;
    while ((m = rx.exec(text)) !== null) out.push(m[0]);
    return out;
  }

  function relativeDue(text, invoiceDate) {
    const t = text.toLowerCase();
    if (/due (?:on|upon) receipt|payable (?:on|upon) receipt|due immediately/.test(t)) return addDays(invoiceDate, 0);
    const m = /\bnet\s*(\d{1,3})\b|(?:within|in)\s+(\d{1,3})\s+days|(\d{1,3})\s+days/.exec(t);
    if (m) return addDays(invoiceDate, parseInt(m[1] || m[2] || m[3], 10));
    return null;
  }

  function fieldCodes(errors) { const f = {}; for (const e of errors) f[e.field] = e.code; return f; }
  function makeFix(obj, log) {
    return function (field, value, why) {
      const cur = obj[field] === undefined ? null : obj[field];
      if (value !== null && value !== undefined && value !== cur) {
        log.push({ field: field, from: cur, to: value, why: why });
        obj[field] = value;
        return true;
      }
      return false;
    };
  }

  function repairInvoice(obj, raw, errors, text, log) {
    const lines = linesOf(text), fields = fieldCodes(errors), fix = makeFix(obj, log);
    let changed = false;
    const code = fields.invoice_number;
    if (code === "missing") {
      let v = null;
      const m = /(?:bill|receipt|ref(?:erence)?|document)\s*(?:no\.?|number|#)?\s*[:#.]?\s*([A-Za-z0-9][A-Za-z0-9/-]*\d[A-Za-z0-9/-]*)/i.exec(text);
      if (m) v = m[1];
      changed = fix("invoice_number", v && v.toUpperCase(), "invoice number not found under an 'Invoice' label; used a 'Bill/Ref No.' label") || changed;
    } else if (code === "pattern") {
      changed = fix("invoice_number", obj.invoice_number.toUpperCase().replace(/[^A-Z0-9/-]/g, "").replace(/^[-/]+|[-/]+$/g, ""), "normalised the invoice number (upper case, stray characters removed)") || changed;
    }
    if (["missing", "format", "type"].indexOf(fields.invoice_date) >= 0) {
      let v = null;
      for (const ln of lines) {
        if (/due|terms/i.test(ln)) continue;
        v = parseDate(ln);
        if (v) break;
      }
      changed = fix("invoice_date", v, "no labelled issue date; used the first date in the document") || changed;
    }
    const inv = obj.invoice_date;
    const invOk = typeof inv === "string" && /^\d{4}-\d{2}-\d{2}$/.test(inv);
    if (["missing", "format", "type"].indexOf(fields.due_date) >= 0 && invOk)
      changed = fix("due_date", relativeDue(text, inv), "due date given as payment terms; computed from the invoice date") || changed;
    if (fields.due_date === "order") {
      const a = raw.invoice_date, b = raw.due_date;
      if (isAmbiguousNumericDate(a) || isAmbiguousNumericDate(b)) {
        const a2 = parseDate(a, true), b2 = parseDate(b, true);
        if (a2 && b2 && b2 >= a2) {
          changed = fix("invoice_date", a2, "due date was before the issue date; re-read both dates month-first (US style)") || changed;
          changed = fix("due_date", b2, "due date was before the issue date; re-read both dates month-first (US style)") || changed;
        }
      }
    }
    if (fields.bill_to_email === "format") {
      changed = fix("bill_to_email", cleanEmail(obj.bill_to_email), "cleaned the e-mail address") || changed;
    } else if (fields.bill_to_email === "missing") {
      const cands = emailsIn(text).filter((e) => !SERVICE_MAIL.test(e));
      changed = fix("bill_to_email", cands.length ? cleanEmail(cands[0]) : null, "no 'Bill to' e-mail; used the first non-service address") || changed;
    }
    if (["missing", "enum", "type"].indexOf(fields.currency) >= 0) {
      let v = null;
      const rx = new RegExp(CURRENCY_TOKENS, "g");
      let m;
      while ((m = rx.exec(text)) !== null) {
        const tok = m[0];
        const c = /^[A-Z]{3}$/.test(tok) ? tok : (tok in SYMBOLS ? SYMBOLS[tok] : null);
        if (CURRENCIES.indexOf(c) >= 0) { v = c; break; }
      }
      changed = fix("currency", v, "currency not recognised next to the total; used the first known currency in the document") || changed;
    }
    const s = obj.subtotal === undefined ? null : obj.subtotal, t = obj.tax === undefined ? null : obj.tax, tot = obj.total === undefined ? null : obj.total;
    const missing = [s, t, tot].filter((x) => x === null).length;
    if (missing === 1) {
      if (tot === null) changed = fix("total", round2(s + t), "total missing; derived as subtotal + tax") || changed;
      else if (t === null) {
        if (/tax[- ]exempt|no tax|zero[- ]rated|0% (?:tax|vat|gst|sst)/i.test(text)) changed = fix("tax", 0.0, "document says no tax applies") || changed;
        else changed = fix("tax", round2(tot - s), "tax missing; derived as total - subtotal") || changed;
      } else changed = fix("subtotal", round2(tot - t), "subtotal missing; derived as total - tax") || changed;
    } else if (fields.total === "sum") {
      const amts = docAmounts(text);
      if (amts.some((x) => near(x, s + t))) changed = fix("total", round2(s + t), "totals did not add up; subtotal + tax appears in the document, so used it as the total") || changed;
      else if (amts.some((x) => near(x, tot - s))) changed = fix("tax", round2(tot - s), "totals did not add up; total - subtotal appears in the document, so used it as the tax") || changed;
      else if (amts.some((x) => near(x, tot - t))) changed = fix("subtotal", round2(tot - t), "totals did not add up; total - tax appears in the document, so used it as the subtotal") || changed;
    }
    return changed;
  }

  function nameFromEmail(addr) {
    const local = addr.split("@")[0];
    const parts = local.split(/[._]/);
    if (parts.length >= 2 && parts.every((p) => /^[a-z]{2,}$/.test(p))) return parts.map((p) => p[0].toUpperCase() + p.slice(1)).join(" ");
    return null;
  }
  function firstObfuscated(text) {
    const m = /[A-Za-z0-9._%+-]+\s*[\[(]?\s*\bat\b\s*[\])]?\s*[A-Za-z0-9-]+(?:\s*[\[(]?\s*\bdot\b\s*[\])]?\s*[A-Za-z]{2,})+/i.exec(text);
    return m ? m[0] : null;
  }

  function repairSupport(obj, raw, errors, text, log) {
    const lines = linesOf(text), fields = fieldCodes(errors), fix = makeFix(obj, log);
    let changed = false;
    const code = fields.customer_email;
    if (code === "format") changed = fix("customer_email", cleanEmail(obj.customer_email), "cleaned the e-mail address (case, brackets, 'at'/'dot')") || changed;
    else if (code === "missing") {
      const cands = emailsIn(text).filter((e) => !SERVICE_MAIL.test(e));
      const v = cands.length ? cands[0] : cleanEmail(firstObfuscated(text));
      changed = fix("customer_email", v ? cleanEmail(v) : null, "no sender address in the header; used the first address in the text") || changed;
    }
    if (fields.customer_name === "missing" || fields.customer_name === "minLength") {
      let v = signoffName(lines) || fromHeader(lines)[0];
      let why = "no name label; used the sign-off or the 'From:' display name";
      if (!v && typeof obj.customer_email === "string" && obj.customer_email.indexOf("@") >= 0) {
        v = nameFromEmail(obj.customer_email);
        why = "no name anywhere; guessed it from the e-mail address (first.last)";
      }
      changed = fix("customer_name", v, why) || changed;
    }
    if (fields.order_id === "pattern") {
      const digits = obj.order_id.replace(/\D/g, "");
      changed = fix("order_id", digits.length === 6 ? "ORD-" + digits : null, "normalised the order number to ORD-123456") || changed;
    }
    return changed;
  }

  function run(text, kind) {
    kind = kind || detectKind(text);
    const raw = extract(text, kind);
    const obj = coerce(raw, kind);
    const firstPass = Object.assign({}, obj);
    const firstErrors = check(firstPass, kind);
    const log = [];
    let errors = firstErrors, rounds = 0;
    while (errors.length && rounds < MAX_ROUNDS) {
      rounds += 1;
      const fn = kind === "invoice" ? repairInvoice : repairSupport;
      if (!fn(obj, raw, errors, text, log)) break;
      errors = check(obj, kind);
    }
    return {
      kind: kind, data: obj, status: errors.length ? "needs_review" : "valid", errors: errors, repairs: log, rounds: rounds,
      first_pass: { data: firstPass, valid: !firstErrors.length, errors: firstErrors }, raw: raw,
    };
  }

  return { run: run, check: check, detectKind: detectKind, SCHEMAS: SCHEMAS, parseDate: parseDate, parseAmount: parseAmount, cleanEmail: cleanEmail };
});
