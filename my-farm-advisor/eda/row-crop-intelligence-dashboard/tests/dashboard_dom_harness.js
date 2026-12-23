"use strict";

/*
 * Dependency-free DOM/event harness for the generated offline dashboard HTML.
 *
 * No browser or headless renderer is installed in the build environment and
 * new dependencies cannot be installed without approval. This harness parses
 * the real generated HTML, executes the embedded dashboard_core.js and
 * dashboard_app.js scripts inside node:vm against a small DOM implementation,
 * stubs Plotly.react to record chart calls, and allows tests to drive real
 * controls (select values + change events, checkbox changes, button clicks).
 *
 * It is NOT a browser renderer and does not perform visual/layout checks.
 */

const fs = require("node:fs");
const vm = require("node:vm");

const VOID_TAGS = new Set([
  "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
  "meta", "param", "source", "track", "wbr",
]);

const ENTITY_MAP = {
  amp: "&",
  lt: "<",
  gt: ">",
  quot: "\"",
  apos: "'",
  nbsp: "\u00a0",
  ndash: "\u2013",
  mdash: "\u2014",
};

function decodeEntities(text) {
  return String(text).replace(/&(#x?[0-9a-fA-F]+|[a-zA-Z]+);/g, (m, code) => {
    if (code[0] === "#") {
      const base = code[1].toLowerCase() === "x" ? 16 : 10;
      const digits = base === 16 ? code.slice(2) : code.slice(1);
      const value = parseInt(digits, base);
      return Number.isFinite(value) ? String.fromCodePoint(value) : m;
    }
    return Object.prototype.hasOwnProperty.call(ENTITY_MAP, code) ? ENTITY_MAP[code] : m;
  });
}

function escapeAttr(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

class TextNode {
  constructor(text, ownerDocument) {
    this.nodeType = 3;
    this.nodeName = "#text";
    this.textContent = String(text);
    this.parentNode = null;
    this.ownerDocument = ownerDocument;
  }
}

class ClassList {
  constructor(element) {
    this.element = element;
  }
  _list() {
    const raw = this.element.getAttribute("class") || "";
    return raw.split(/\s+/).filter(Boolean);
  }
  _write(list) {
    this.element.setAttribute("class", list.join(" "));
  }
  contains(name) {
    return this._list().includes(String(name));
  }
  add(...names) {
    const list = this._list();
    names.forEach((name) => {
      if (name && !list.includes(String(name))) list.push(String(name));
    });
    this._write(list);
  }
  remove(...names) {
    const drop = new Set(names.map(String));
    this._write(this._list().filter((name) => !drop.has(name)));
  }
  toggle(name, force) {
    const has = this.contains(name);
    const next = force === undefined ? !has : Boolean(force);
    if (next && !has) this.add(name);
    if (!next && has) this.remove(name);
    return next;
  }
}

class Element {
  constructor(tagName, ownerDocument) {
    this.nodeType = 1;
    this.tagName = String(tagName).toUpperCase();
    this.nodeName = this.tagName;
    this.ownerDocument = ownerDocument;
    this.attributes = Object.create(null);
    this.children = [];
    this.parentNode = null;
    this._listeners = Object.create(null);
    this._value = undefined;
    this._checked = undefined;
    this._hidden = undefined;
    this.classList = new ClassList(this);
    this.style = {};
  }

  _attrName(name) {
    return String(name).toLowerCase();
  }

  get id() {
    return this.getAttribute("id") || "";
  }
  set id(value) {
    this.setAttribute("id", value);
  }

  get className() {
    return this.getAttribute("class") || "";
  }
  set className(value) {
    this.setAttribute("class", value);
  }

  get hidden() {
    if (this._hidden !== undefined) return Boolean(this._hidden);
    return this.hasAttribute("hidden");
  }
  set hidden(value) {
    this._hidden = Boolean(value);
    if (value) this.setAttribute("hidden", "");
    else this.removeAttribute("hidden");
  }

  get checked() {
    if (this._checked !== undefined) return Boolean(this._checked);
    return this.hasAttribute("checked");
  }
  set checked(value) {
    this._checked = Boolean(value);
    if (value) this.setAttribute("checked", "");
    else this.removeAttribute("checked");
  }

  get disabled() {
    return this.hasAttribute("disabled");
  }
  set disabled(value) {
    if (value) this.setAttribute("disabled", "");
    else this.removeAttribute("disabled");
  }

  getAttribute(name) {
    const key = this._attrName(name);
    return Object.prototype.hasOwnProperty.call(this.attributes, key) ? this.attributes[key] : null;
  }
  setAttribute(name, value) {
    const key = this._attrName(name);
    const val = String(value);
    this.attributes[key] = val;
    if (key === "checked") this._checked = true;
    if (key === "hidden") this._hidden = true;
    if (key === "value" && (this.tagName === "OPTION" || this.tagName === "INPUT" || this.tagName === "SELECT")) {
      this._value = val;
    }
  }
  removeAttribute(name) {
    const key = this._attrName(name);
    delete this.attributes[key];
    if (key === "checked") this._checked = false;
    if (key === "hidden") this._hidden = false;
  }
  hasAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attributes, this._attrName(name));
  }

  appendChild(child) {
    if (!child) return child;
    if (child.parentNode && child.parentNode.children) {
      const idx = child.parentNode.children.indexOf(child);
      if (idx >= 0) child.parentNode.children.splice(idx, 1);
    }
    child.parentNode = this;
    child.ownerDocument = this.ownerDocument;
    this.children.push(child);
    return child;
  }
  removeChild(child) {
    const idx = this.children.indexOf(child);
    if (idx >= 0) {
      this.children.splice(idx, 1);
      child.parentNode = null;
    }
    return child;
  }

  get childrenElements() {
    return this.children.filter((c) => c.nodeType === 1);
  }
  get firstChild() {
    return this.children[0] || null;
  }
  get nextSibling() {
    if (!this.parentNode) return null;
    const list = this.parentNode.children;
    const idx = list.indexOf(this);
    return idx >= 0 && idx + 1 < list.length ? list[idx + 1] : null;
  }
  get tagNameLower() {
    return this.tagName.toLowerCase();
  }

  get textContent() {
    return this.children.map((c) => c.textContent).join("");
  }
  set textContent(value) {
    this.children = [];
    if (value !== null && value !== undefined && String(value) !== "") {
      const node = new TextNode(String(value), this.ownerDocument);
      this.appendChild(node);
    }
  }

  get innerHTML() {
    return this.children.map(serializeNode).join("");
  }
  set innerHTML(html) {
    this.children = [];
    if (this.tagName === "SELECT") this._value = undefined;
    const parsed = parseHtmlFragment(String(html), this.ownerDocument);
    parsed.forEach((node) => this.appendChild(node));
  }

  get outerHTML() {
    return serializeNode(this);
  }

  // Select/option value handling.
  get value() {
    if (this.tagName === "SELECT") {
      const opts = this.options;
      if (this._value !== undefined) {
        const match = opts.find((o) => o.value === this._value);
        return match ? this._value : "";
      }
      return opts.length ? opts[0].value : "";
    }
    if (this.tagName === "OPTION") {
      if (this._value !== undefined) return String(this._value);
      const attr = this.getAttribute("value");
      if (attr !== null) return attr;
      return this.textContent;
    }
    if (this._value !== undefined) return String(this._value);
    const attr = this.getAttribute("value");
    return attr !== null ? attr : "";
  }
  set value(v) {
    if (this.tagName === "OPTION") {
      this._value = v === null || v === undefined ? undefined : String(v);
    } else if (this.tagName === "SELECT") {
      this._value = v === null || v === undefined ? undefined : String(v);
    } else {
      this._value = v === null || v === undefined ? undefined : String(v);
    }
  }

  get options() {
    if (this.tagName !== "SELECT") return [];
    const out = [];
    const walk = (node) => {
      node.children.forEach((child) => {
        if (child.nodeType === 1) {
          if (child.tagName === "OPTION") out.push(child);
          else walk(child);
        }
      });
    };
    walk(this);
    return out;
  }

  get selectedIndex() {
    if (this.tagName !== "SELECT") return -1;
    const opts = this.options;
    const val = this.value;
    return opts.findIndex((o) => o.value === val);
  }
  set selectedIndex(index) {
    if (this.tagName === "SELECT") {
      const opts = this.options;
      const opt = opts[index];
      this._value = opt ? opt.value : undefined;
    }
  }

  addEventListener(type, handler) {
    if (typeof handler !== "function") return;
    if (!this._listeners[type]) this._listeners[type] = [];
    this._listeners[type].push(handler);
  }
  on(type, handler) {
    this.addEventListener(type, handler);
    return this;
  }
  emit(type, payload) {
    this.dispatchEvent(Object.assign({}, payload || {}, { type }));
    return this;
  }
  removeEventListener(type, handler) {
    if (!this._listeners[type]) return;
    this._listeners[type] = this._listeners[type].filter((h) => h !== handler);
  }
  dispatchEvent(event) {
    const evt = event || { type: "event" };
    if (!evt.target) evt.target = this;
    evt.currentTarget = this;
    const prop = this["on" + evt.type];
    if (typeof prop === "function") prop.call(this, evt);
    const list = (this._listeners[evt.type] || []).slice();
    list.forEach((fn) => fn.call(this, evt));
    return true;
  }
  click() {
    this.dispatchEvent({ type: "click", target: this });
  }
  focus() {}
  blur() {}

  querySelectorAll(selector) {
    const matcher = compileSelector(selector);
    const out = [];
    const walk = (node) => {
      node.children.forEach((child) => {
        if (child.nodeType !== 1) return;
        if (matcher(child)) out.push(child);
        walk(child);
      });
    };
    walk(this);
    return out;
  }
  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }

  getElementsByTagName(tag) {
    const wanted = String(tag).toUpperCase();
    const matcher = (el) => wanted === "*" || el.tagName === wanted;
    const out = [];
    const walk = (node) => {
      node.children.forEach((child) => {
        if (child.nodeType !== 1) return;
        if (matcher(child)) out.push(child);
        walk(child);
      });
    };
    walk(this);
    return out;
  }
}

function serializeNode(node) {
  if (!node) return "";
  if (node.nodeType === 3) return node.textContent;
  const tag = node.tagName.toLowerCase();
  const attrs = Object.keys(node.attributes)
    .map((key) => ` ${key}="${escapeAttr(node.attributes[key])}"`)
    .join("");
  if (VOID_TAGS.has(tag)) return `<${tag}${attrs}>`;
  const inner = node.children.map(serializeNode).join("");
  return `<${tag}${attrs}>${inner}</${tag}>`;
}

function compileCompound(raw) {
  let rest = raw;
  let tag = null;
  let id = null;
  const classes = [];
  const attrs = [];
  let checked = false;
  let disabled = false;

  const tagMatch = rest.match(/^[a-zA-Z][a-zA-Z0-9-]*/);
  if (tagMatch) {
    tag = tagMatch[0].toUpperCase();
    rest = rest.slice(tagMatch[0].length);
  }
  while (rest.length) {
    if (rest[0] === "#") {
      const m = rest.match(/^#([A-Za-z0-9_-]+)/);
      if (!m) throw new Error(`Unsupported selector: ${raw}`);
      id = m[1];
      rest = rest.slice(m[0].length);
    } else if (rest[0] === ".") {
      const m = rest.match(/^\.([A-Za-z0-9_-]+)/);
      if (!m) throw new Error(`Unsupported selector: ${raw}`);
      classes.push(m[1]);
      rest = rest.slice(m[0].length);
    } else if (rest[0] === "[") {
      const m = rest.match(
        /^\[([A-Za-z0-9_:-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\]]+)))?\]/
      );
      if (!m) throw new Error(`Unsupported selector: ${raw}`);
      const name = m[1];
      const value = m[2] !== undefined ? m[2] : m[3] !== undefined ? m[3] : m[4];
      attrs.push({ name, value });
      rest = rest.slice(m[0].length);
    } else if (rest[0] === ":") {
      const m = rest.match(/^:([A-Za-z0-9_-]+)/);
      if (!m) throw new Error(`Unsupported selector: ${raw}`);
      const pseudo = m[1];
      if (pseudo === "checked") checked = true;
      else if (pseudo === "disabled") disabled = true;
      else throw new Error(`Unsupported pseudo class: ${pseudo}`);
      rest = rest.slice(m[0].length);
    } else {
      throw new Error(`Unsupported selector: ${raw}`);
    }
  }
  return (el) => {
    if (tag && el.tagName !== tag) return false;
    if (id && el.id !== id) return false;
    for (const cls of classes) if (!el.classList.contains(cls)) return false;
    for (const attr of attrs) {
      const actual = el.getAttribute(attr.name);
      if (attr.value === undefined) {
        if (actual === null) return false;
      } else if (actual !== attr.value) {
        return false;
      }
    }
    if (checked && !el.checked) return false;
    if (disabled && !el.disabled) return false;
    return true;
  };
}

function compileSelector(selector) {
  const raw = String(selector).trim();
  // Comma lists and descendant combinators cover the selectors used by the
  // dashboard and tests; child/sibling combinators are not needed.
  if (raw.includes(",")) {
    const parts = raw.split(",").map((p) => compileSelector(p.trim()));
    return (el) => parts.some((fn) => fn(el));
  }
  const parts = raw.split(/\s+/).filter(Boolean);
  const matchers = parts.map((part) => compileCompound(part));
  if (matchers.length === 1) return matchers[0];
  return (el) => {
    if (!matchers[matchers.length - 1](el)) return false;
    let node = el.parentNode;
    let idx = matchers.length - 2;
    while (node && idx >= 0) {
      if (node.nodeType === 1 && matchers[idx](node)) idx -= 1;
      node = node.parentNode;
    }
    return idx < 0;
  };
}

function parseHtmlFragment(html, ownerDocument) {
  const root = { children: [] };
  const stack = [root];
  let i = 0;
  const len = html.length;

  function current() {
    return stack[stack.length - 1];
  }
  function append(node) {
    const parent = current();
    if (parent.appendChild) parent.appendChild(node);
    else parent.children.push(node);
  }

  while (i < len) {
    if (html.startsWith("<!--", i)) {
      const end = html.indexOf("-->", i + 4);
      i = end >= 0 ? end + 3 : len;
      continue;
    }
    if (html[i] === "<") {
      if (html.startsWith("<!", i) || html.startsWith("<?", i)) {
        const end = html.indexOf(">", i);
        i = end >= 0 ? end + 1 : len;
        continue;
      }
      if (html.startsWith("</", i)) {
        const end = html.indexOf(">", i);
        if (end < 0) break;
        const name = html.slice(i + 2, end).trim().toUpperCase();
        for (let s = stack.length - 1; s >= 1; s -= 1) {
          if (stack[s].tagName === name) {
            stack.length = s;
            break;
          }
        }
        i = end + 1;
        continue;
      }
      // Opening tag; find closing '>' while respecting quotes.
      let j = i + 1;
      let quote = null;
      for (; j < len; j += 1) {
        const ch = html[j];
        if (quote) {
          if (ch === quote) quote = null;
        } else if (ch === '"' || ch === "'") {
          quote = ch;
        } else if (ch === ">") {
          break;
        }
      }
      if (j >= len) break;
      const rawTag = html.slice(i + 1, j);
      const selfClosing = /\/\s*$/.test(rawTag);
      const content = selfClosing ? rawTag.replace(/\/\s*$/, "") : rawTag;
      const nameMatch = content.match(/^\s*([a-zA-Z][a-zA-Z0-9-]*)/);
      if (!nameMatch) {
        i = j + 1;
        continue;
      }
      const tagName = nameMatch[1];
      const el = new Element(tagName, ownerDocument);
      const attrText = content.slice(nameMatch[0].length);
      const attrRe = /([^\s=\/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;
      let am;
      while ((am = attrRe.exec(attrText))) {
        const name = am[1];
        let value = "";
        if (am[2] !== undefined) value = am[2];
        else if (am[3] !== undefined) value = am[3];
        else if (am[4] !== undefined) value = am[4];
        el.setAttribute(name, decodeEntities(value));
      }
      append(el);
      const lower = tagName.toLowerCase();
      if (!selfClosing && !VOID_TAGS.has(lower)) stack.push(el);
      i = j + 1;
      continue;
    }
    // Text until next '<'
    let next = html.indexOf("<", i);
    if (next < 0) next = len;
    const text = decodeEntities(html.slice(i, next));
    if (text) {
      const parent = current();
      const node = new TextNode(text, ownerDocument);
      if (parent.appendChild) parent.appendChild(node);
      else parent.children.push(node);
    }
    i = next;
  }
  return root.children;
}

class Document {
  constructor() {
    this.nodeType = 9;
    this.readyState = "complete";
    this._root = new Element("document", this);
    this.documentElement = null;
    this.head = null;
    this.body = null;
    this.defaultView = null;
  }
  createElement(tag) {
    return new Element(tag, this);
  }
  createTextNode(text) {
    return new TextNode(text, this);
  }
  getElementById(id) {
    const matcher = (el) => el.id === String(id);
    const walk = (node) => {
      for (const child of node.children) {
        if (child.nodeType !== 1) continue;
        if (matcher(child)) return child;
        const found = walk(child);
        if (found) return found;
      }
      return null;
    };
    return walk(this._root);
  }
  querySelectorAll(selector) {
    return this._root.querySelectorAll(selector);
  }
  querySelector(selector) {
    return this._root.querySelector(selector);
  }
  getElementsByTagName(tag) {
    return this._root.getElementsByTagName(tag);
  }
  addEventListener() {}
  removeEventListener() {}
  dispatchEvent() {
    return true;
  }
  loadHtml(html) {
    this._root.children = [];
    const nodes = parseHtmlFragment(html, this);
    nodes.forEach((node) => this._root.appendChild(node));
    this.documentElement = this._root.children.find(
      (n) => n.nodeType === 1 && n.tagName === "HTML"
    ) || null;
    const findTag = (node, tag) => {
      if (!node || node.nodeType !== 1) return null;
      if (node.tagName === tag) return node;
      for (const child of node.children) {
        const found = findTag(child, tag);
        if (found) return found;
      }
      return null;
    };
    this.head = findTag(this.documentElement, "HEAD");
    this.body = findTag(this.documentElement, "BODY");
  }
}

function extractScripts(html) {
  const blocks = [];
  const re = /<script>([\s\S]*?)<\/script>/g;
  let match;
  while ((match = re.exec(html))) {
    blocks.push({ index: match.index, content: match[1] });
  }
  if (blocks.length < 3) {
    throw new Error(`Expected embedded Plotly/core/app script blocks, found ${blocks.length}`);
  }
  const core = blocks[blocks.length - 2].content;
  const app = blocks[blocks.length - 1].content;
  if (!core.includes("RCIDCore")) throw new Error("Embedded core script block not identified");
  if (!app.includes("dashboard-payload")) throw new Error("Embedded app script block not identified");
  return { core, app };
}

function extractPayload(html) {
  const match = html.match(
    /<script type="application\/json" id="dashboard-payload">([\s\S]*?)<\/script>/
  );
  if (!match) throw new Error("Embedded dashboard payload not found");
  return JSON.parse(match[1]);
}

function stripNonMarkup(html) {
  return String(html)
    .replace(/<script[\s\S]*?<\/script>/gi, "")
    .replace(/<style[\s\S]*?<\/style>/gi, "")
    .replace(/<!--[\s\S]*?-->/g, "");
}

function loadDashboard(htmlPath) {
  const html = fs.readFileSync(htmlPath, "utf8");
  const payload = extractPayload(html);
  const { core, app } = extractScripts(html);

  const document = new Document();
  document.loadHtml(stripNonMarkup(html));
  // Keep the payload script element referenced by the app; scripts are not
  // executed by the harness, only core/app are run explicitly via vm.
  const payloadEl = document.createElement("script");
  payloadEl.id = "dashboard-payload";
  payloadEl.textContent = JSON.stringify(payload);
  if (document.body) document.body.appendChild(payloadEl);
  else document._root.appendChild(payloadEl);

  const recorded = {
    htmlPath,
    plotlyCalls: [],
    plotlyResizes: [],
    plotlyPurges: [],
    consoleErrors: [],
    consoleWarnings: [],
    networkCalls: [],
  };

  function recordPlot(kind, el, traces, layout, plotConfig) {
    // Normalise recorded Plotly arguments into the harness realm so tests
    // can compare arrays/objects with strict deepEqual. Plotly argument data
    // are plain JSON-compatible values.
    const hostTraces = traces === undefined ? traces : JSON.parse(JSON.stringify(traces));
    const hostLayout = layout === undefined ? layout : JSON.parse(JSON.stringify(layout));
    const entry = { kind, id: el ? el.id : null, traces: hostTraces, layout: hostLayout, config: plotConfig };
    recorded.plotlyCalls.push(entry);
    if (el) {
      el.__plotly = entry;
      el.data = hostTraces;
      // Keep chart containers non-empty like a rendered plot, but do not
      // clear any existing callout when re-rendering.
      if (!el.querySelector("svg")) el.innerHTML = '<svg class="plotly-stub"></svg>';
    }
    return Promise.resolve();
  }

  const plotly = {
    newPlot(el, traces, layout, plotConfig) {
      return recordPlot("newPlot", el, traces, layout, plotConfig);
    },
    react(el, traces, layout, plotConfig) {
      return recordPlot("react", el, traces, layout, plotConfig);
    },
    purge(el) {
      recorded.plotlyPurges.push(el ? el.id : null);
      if (el) {
        el.__plotly = null;
        el.data = undefined;
      }
    },
    Plots: {
      resize(el) {
        recorded.plotlyResizes.push(el ? el.id : null);
        return Promise.resolve();
      },
    },
  };

  const sandbox = {
    console: {
      log: () => {},
      info: () => {},
      debug: () => {},
      warn: (...args) => recorded.consoleWarnings.push(args.map(String).join(" ")),
      error: (...args) => recorded.consoleErrors.push(args.map(String).join(" ")),
    },
    document,
    Plotly: plotly,
    navigator: { onLine: false },
    fetch: (...args) => {
      recorded.networkCalls.push(`fetch:${String(args[0])}`);
      throw new Error("Network access blocked by offline test harness");
    },
    XMLHttpRequest: function XMLHttpRequest() {
      recorded.networkCalls.push("XMLHttpRequest");
      throw new Error("Network access blocked by offline test harness");
    },
    WebSocket: function WebSocket() {
      recorded.networkCalls.push("WebSocket");
      throw new Error("Network access blocked by offline test harness");
    },
    sendBeacon: (...args) => {
      recorded.networkCalls.push(`sendBeacon:${String(args[0])}`);
      return false;
    },
  };

  const context = vm.createContext(sandbox);
  vm.runInContext("window = globalThis; self = globalThis;", context);
  sandbox.window.document = document;
  sandbox.window.Plotly = plotly;
  document.defaultView = sandbox.window;

  // Capture uncaught errors from event handlers executed via vm functions.
  const errors = [];
  try {
    vm.runInContext(core, context, { filename: `${htmlPath}#core` });
    vm.runInContext(app, context, { filename: `${htmlPath}#app` });
  } catch (err) {
    errors.push(err);
    throw err;
  }

  function getById(id) {
    return document.getElementById(id);
  }

  function setSelect(idOrEl, value) {
    const el = typeof idOrEl === "string" ? getById(idOrEl) : idOrEl;
    if (!el) throw new Error(`Select not found: ${idOrEl}`);
    const allowed = el.options.map((o) => o.value);
    if (!allowed.includes(String(value))) {
      throw new Error(
        `Option ${value} not available in ${el.id || el.tagName}; options=${JSON.stringify(allowed)}`
      );
    }
    el.value = String(value);
    el.dispatchEvent({ type: "change", target: el });
    return el;
  }

  function setCheckbox(elOrSelector, checked) {
    const el = typeof elOrSelector === "string"
      ? document.querySelector(elOrSelector)
      : elOrSelector;
    if (!el) throw new Error(`Checkbox not found: ${elOrSelector}`);
    el.checked = Boolean(checked);
    el.dispatchEvent({ type: "change", target: el });
    return el;
  }

  function clickButton(idOrEl) {
    const el = typeof idOrEl === "string" ? getById(idOrEl) : idOrEl;
    if (!el) throw new Error(`Button/element not found: ${idOrEl}`);
    el.click();
    return el;
  }

  function lastPlotlyCall(id) {
    const calls = recorded.plotlyCalls.filter((c) => c.id === id);
    return calls.length ? calls[calls.length - 1] : null;
  }

  function emitPlotClick(id, point) {
    const el = getById(id);
    if (!el) throw new Error(`Plot element not found: ${id}`);
    el.emit("plotly_click", { points: [point || {}] });
  }

  function sectionText(sectionId) {
    const sec = getById(sectionId);
    return sec ? sec.textContent : "";
  }

  return {
    htmlPath,
    html,
    document,
    window: sandbox.window,
    payload,
    recorded,
    errors,
    getById,
    setSelect,
    setCheckbox,
    clickButton,
    lastPlotlyCall,
    emitPlotClick,
    sectionText,
    queryAll: (selector) => document.querySelectorAll(selector),
    query: (selector) => document.querySelector(selector),
  };
}

function listHtmlViews(runtimeRoot) {
  const dir = runtimeRoot
    ? runtimeRoot
    : process.env.DATA_PIPELINE_DATA_ROOT
      ? require("node:path").join(
          process.env.DATA_PIPELINE_DATA_ROOT,
          "row-crop-intelligence-dashboard",
          "dashboard"
        )
      : require("node:path").join(
          require("node:os").homedir(),
          "my-farm-advisor-runtime",
          "row-crop-intelligence-dashboard",
          "dashboard"
        );
  const scopes = ["all", "brentwood", "caroleese", "kanoona", "rio", "tullokan", "woodlands"];
  return scopes.map((scope) => ({
    scope,
    path: require("node:path").join(dir, `row_crop_intelligence_dashboard_${scope}.html`),
  }));
}

module.exports = {
  Document,
  Element,
  TextNode,
  loadDashboard,
  listHtmlViews,
  parseHtmlFragment,
};
