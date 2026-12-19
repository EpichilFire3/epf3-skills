// The in-page half of the visual audit (visual-audit.py): the browser evaluates this file once per
// render and then calls window.__audit.run(...). Plain DOM and CSSOM, no dependency, so it measures
// what the browser resolved (rem, calc(), var() chains, light-dark()) and not what a parser guessed.
(() => {
  "use strict";

  const TOL = 0.5; // px; the spec's tolerance for every length comparison
  const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "LINK", "META", "HEAD", "TITLE", "BR", "OPTION", "OPTGROUP"]);
  const INTERACTIVE = 'a[href], button, input:not([type="hidden"]), select, textarea, summary, [role="button"], [role="link"], [role="checkbox"], [role="radio"], [role="switch"], [role="tab"], [role="menuitem"], [tabindex]:not([tabindex="-1"])';
  const AXIS_PROP = { spacing: "padding-left", type: "font-size", colour: "color", radius: "border-top-left-radius" };
  const SIDES = ["top", "right", "bottom", "left"];

  const styles = new Map();
  const style = (el) => {
    let cs = styles.get(el);
    if (!cs) styles.set(el, (cs = getComputedStyle(el)));
    return cs;
  };

  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 1;
  const paint = canvas.getContext("2d", { willReadFrequently: true });
  const colours = new Map();

  // [r, g, b, a] in sRGB, or null for a string the browser does not take as a colour. The canvas
  // converts oklch(), color-mix() and the rest, which a regex on getComputedStyle would not.
  function rgba(text) {
    if (colours.has(text)) return colours.get(text);
    paint.clearRect(0, 0, 1, 1);
    paint.fillStyle = "#010203";
    paint.fillStyle = text;
    let out = null;
    if (paint.fillStyle !== "#010203" || /^#010203$/i.test(text.trim())) {
      paint.fillRect(0, 0, 1, 1);
      const d = paint.getImageData(0, 0, 1, 1).data;
      out = [d[0], d[1], d[2], Math.round((d[3] / 255) * 100) / 100];
    }
    colours.set(text, out);
    return out;
  }

  const sameColour = (a, b) => Math.abs(a[0] - b[0]) <= 1 && Math.abs(a[1] - b[1]) <= 1 && Math.abs(a[2] - b[2]) <= 1 && Math.abs(a[3] - b[3]) <= 0.02;
  const hex = (c) => "#" + c.slice(0, 3).map((v) => v.toString(16).padStart(2, "0")).join("") + (c[3] < 1 ? Math.round(c[3] * 255).toString(16).padStart(2, "0") : "");
  const luminance = (c) => {
    const [r, g, b] = c.slice(0, 3).map((v) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const over = (top, under) => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);

  function selectorOf(el) {
    if (el === document.documentElement) return "html";
    const parts = [];
    for (let cur = el; cur && cur !== document.documentElement; cur = cur.parentElement) {
      let part = cur.localName;
      if (cur.id && document.querySelectorAll("#" + CSS.escape(cur.id)).length === 1) part = "#" + CSS.escape(cur.id);
      else {
        part += [...cur.classList].slice(0, 2).map((c) => "." + CSS.escape(c)).join("");
        const same = cur.parentElement ? [...cur.parentElement.children].filter((c) => c.localName === cur.localName) : [];
        if (same.length > 1) part += ":nth-of-type(" + (same.indexOf(cur) + 1) + ")";
      }
      parts.unshift(part);
      try {
        if (part[0] === "#" || document.querySelectorAll(parts.join(" > ")).length === 1) break;
      } catch (e) {
        break;
      }
    }
    return parts.join(" > ");
  }

  const px = (n) => Math.round(n * 100) / 100 + "px";

  function visibleElements() {
    const out = [];
    for (const el of document.body.querySelectorAll("*")) {
      if (SKIP_TAGS.has(el.tagName) || el.closest("svg") !== null && el.localName !== "svg") continue;
      const cs = style(el);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      const r = el.getBoundingClientRect();
      if (r.width <= 0 && r.height <= 0) continue;
      out.push(el);
    }
    return out;
  }

  const ownTextNodes = (el) => [...el.childNodes].filter((n) => n.nodeType === 3 && n.nodeValue.trim() !== "");
  const hasOwnText = (el) => ownTextNodes(el).length > 0;

  function textRects(el) {
    const out = [];
    for (const node of ownTextNodes(el)) {
      const range = document.createRange();
      range.selectNodeContents(node);
      for (const r of range.getClientRects()) if (r.width > 0 && r.height > 0) out.push(r);
    }
    return out;
  }

  function declaredRootProperties() {
    const names = new Set();
    const visit = (rules) => {
      for (const rule of rules) {
        if (rule.style && /(^|[\s,])(:root|html)([\s,:]|$)/.test(rule.selectorText || "")) {
          for (const name of rule.style) if (name.startsWith("--")) names.add(name);
        }
        if (rule.cssRules && (!rule.media || matchMedia(rule.media.mediaText).matches)) visit(rule.cssRules);
      }
    };
    for (const sheet of document.styleSheets) {
      try {
        visit(sheet.cssRules);
      } catch (e) {
        // a cross-origin sheet is closed to the CSSOM; its tokens reach the audit through the table
      }
    }
    for (const name of document.documentElement.style) if (name.startsWith("--")) names.add(name);
    return [...names];
  }

  // Lengths are classed by name, kept only where the resolved text fits the axis it names. A colour is
  // classed by its value, since no length reads as one: `--paper` and `--text-muted` are both colours.
  function axisOfToken(name, raw) {
    const n = name.slice(2).toLowerCase();
    if (n === "spacing") return null;
    const axes = [];
    if (/spac(e|ing)|gap|pad/.test(n)) axes.push("spacing");
    if (/font-size|text/.test(n)) axes.push("type");
    if (/radius/.test(n)) axes.push("radius");
    axes.push("colour");
    return axes.find((axis) => CSS.supports(AXIS_PROP[axis], raw)) || null;
  }

  function resolveToken(name, axis) {
    const probe = document.createElement("span");
    probe.style.cssText = "position:absolute;visibility:hidden;pointer-events:none";
    document.body.appendChild(probe);
    probe.style.setProperty(AXIS_PROP[axis], "var(" + name + ")");
    const value = getComputedStyle(probe)[AXIS_PROP[axis]];
    probe.remove();
    return axis === "colour" ? rgba(value) : parseFloat(value);
  }

  function tokenSet(tokens) {
    const root = getComputedStyle(document.documentElement);
    const sets = { spacing: [], type: [], colour: [], radius: [] };
    const unresolved = [];
    const named = tokens || declaredRootProperties().map((name) => ({ name, axis: null }));
    for (const { name, axis: given } of named) {
      const raw = root.getPropertyValue(name).trim();
      if (raw === "") {
        if (tokens) unresolved.push(name);
        continue;
      }
      const axis = given || axisOfToken(name, raw);
      if (!sets[axis]) continue;
      const value = resolveToken(name, axis);
      if (value !== null && !Number.isNaN(value)) sets[axis].push(value);
    }
    const spacingNames = declaredRootProperties().filter((n) => n.startsWith("--spacing-"));
    const notLocked = root.getPropertyValue("--spacing").trim() !== "" && spacingNames.length === 0;
    return { sets, unresolved, notLocked };
  }

  const fmtLengths = (set) => {
    const sorted = [...new Set(set.map((v) => Math.round(v * 100) / 100))].sort((a, b) => a - b);
    return sorted.slice(0, 14).map((v) => v + "px").join(", ") + (sorted.length > 14 ? ", ... (" + sorted.length + ")" : "");
  };
  const fmtColours = (set) => {
    const all = [...new Set(set.map(hex))];
    return all.slice(0, 10).join(", ") + (all.length > 10 ? ", ... (" + all.length + ")" : "");
  };

  // `margin: 0 auto` computes to used pixels, so the declared value is read from the rules that match.
  function hasAutoMargin(el, side) {
    const props = ["margin-" + side, side === "left" || side === "right" ? "margin-inline" : "margin-block"].concat(
      side === "left" ? ["margin-inline-start"] : side === "right" ? ["margin-inline-end"] : side === "top" ? ["margin-block-start"] : ["margin-block-end"]
    );
    const hits = (decl) => props.some((p) => decl.getPropertyValue(p).split(/\s+/).includes("auto"));
    if (hits(el.style)) return true;
    const visit = (rules) => {
      for (const rule of rules) {
        if (rule.style && rule.selectorText) {
          let matches = false;
          try {
            matches = el.matches(rule.selectorText);
          } catch (e) {
            matches = false;
          }
          if (matches && hits(rule.style)) return true;
        }
        if (rule.cssRules && (!rule.media || matchMedia(rule.media.mediaText).matches) && visit(rule.cssRules)) return true;
      }
      return false;
    };
    for (const sheet of document.styleSheets) {
      try {
        if (visit(sheet.cssRules)) return true;
      } catch (e) {
        // closed sheet: nothing to read
      }
    }
    return false;
  }

  // What a page that styles nothing gets, read from a blank frame: html and body carry the page-wide
  // values, so they are measured, but the browser's own 16px, black text and 8px body margin are not the
  // page's to answer for.
  function unstyledPage() {
    const frame = document.createElement("iframe");
    frame.style.cssText = "position:absolute;visibility:hidden;width:0;height:0";
    document.body.appendChild(frame);
    const html = frame.contentWindow.getComputedStyle(frame.contentDocument.documentElement);
    const body = frame.contentWindow.getComputedStyle(frame.contentDocument.body);
    const blank = { fontSize: html.fontSize, color: html.color, bodyMargin: body.marginTop };
    frame.remove();
    return blank;
  }

  function offScale(sets, els) {
    const out = [];
    const blank = unstyledPage();
    const lengthOk = (set, v) => v === 0 || set.some((s) => Math.abs(s - Math.abs(v)) <= TOL);
    const colourOk = (set, c) => c[3] === 0 || set.some((s) => sameColour(s, c));
    const found = (el, check, list, expected) => {
      if (list.length) out.push({ el, check, measured: list.join(", "), expected, els: [el] });
    };
    for (const el of els) {
      const cs = style(el);
      const parent = el.parentElement ? style(el.parentElement) : blank;
      const carriesPage = el === document.body || el === document.documentElement;
      if (sets.spacing.length) {
        const pads = SIDES.filter((s) => !lengthOk(sets.spacing, parseFloat(cs["padding-" + s]))).map((s) => "padding-" + s + " " + cs["padding-" + s]);
        found(el, "padding", pads, fmtLengths(sets.spacing));
        const margins = SIDES.filter((s) => !hasAutoMargin(el, s) && !(el === document.body && cs["margin-" + s] === blank.bodyMargin) && !lengthOk(sets.spacing, parseFloat(cs["margin-" + s]))).map((s) => "margin-" + s + " " + cs["margin-" + s]);
        found(el, "margin", margins, fmtLengths(sets.spacing));
        const gaps = ["row-gap", "column-gap"].filter((g) => cs[g] !== "normal" && !lengthOk(sets.spacing, parseFloat(cs[g]))).map((g) => g + " " + cs[g]);
        found(el, "gap", gaps, fmtLengths(sets.spacing));
      }
      if (sets.type.length && parent.fontSize !== cs.fontSize && !lengthOk(sets.type, parseFloat(cs.fontSize))) {
        found(el, "font-size", ["font-size " + cs.fontSize], fmtLengths(sets.type));
      }
      if (sets.colour.length) {
        const text = rgba(cs.color);
        if ((hasOwnText(el) || carriesPage) && parent.color !== cs.color && text && !colourOk(sets.colour, text)) found(el, "text-color", [hex(text)], fmtColours(sets.colour));
        const bg = rgba(cs.backgroundColor);
        if (bg && !colourOk(sets.colour, bg)) found(el, "background-color", [hex(bg)], fmtColours(sets.colour));
        const borders = SIDES.filter((s) => parseFloat(cs["border-" + s + "-width"]) > 0 && !["none", "hidden"].includes(cs["border-" + s + "-style"]))
          .map((s) => [s, rgba(cs["border-" + s + "-color"])])
          .filter(([, c]) => c && !colourOk(sets.colour, c))
          .map(([s, c]) => "border-" + s + "-color " + hex(c));
        found(el, "border-color", borders, fmtColours(sets.colour));
      }
      if (sets.radius.length) {
        const corners = ["top-left", "top-right", "bottom-right", "bottom-left"].filter((c) => !lengthOk(sets.radius, parseFloat(cs["border-" + c + "-radius"]))).map((c) => "border-" + c + "-radius " + cs["border-" + c + "-radius"]);
        found(el, "border-radius", corners, fmtLengths(sets.radius));
      }
    }
    return out;
  }

  const isClippedByAncestor = (el) => {
    for (let a = el.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      if (style(a).overflowX !== "visible") return true;
    }
    return false;
  };

  // The scan lists at most 6 findings no exception row accepts: an accepted one is kept for the report and
  // does not use up the limit.
  function overflow(els, exceptions) {
    const out = [];
    let open = 0;
    const add = (finding) => {
      out.push(finding);
      if (!accepted(finding, exceptions)) open++;
    };
    const root = document.documentElement;
    if (root.scrollWidth > root.clientWidth + TOL) {
      add({ el: root, check: "overflow", measured: "scrollWidth " + root.scrollWidth + "px", expected: "<= " + root.clientWidth + "px", els: [root] });
    }
    const beyond = (el) => el.getBoundingClientRect().right > root.clientWidth + TOL;
    for (const el of els) {
      if (!beyond(el) || (el.parentElement && el.parentElement !== document.body && beyond(el.parentElement)) || isClippedByAncestor(el)) continue;
      add({ el, check: "overflow", measured: "right edge " + px(el.getBoundingClientRect().right), expected: "<= " + root.clientWidth + "px", els: [el] });
      if (open >= 6) break;
    }
    return out;
  }

  function isStackingContext(el, cs) {
    const parent = el.parentElement ? style(el.parentElement) : null;
    const flexItem = parent && /flex|grid/.test(parent.display);
    return (
      ["absolute", "fixed", "sticky"].includes(cs.position) ||
      parseFloat(cs.opacity) < 1 ||
      cs.transform !== "none" ||
      cs.filter !== "none" ||
      cs.perspective !== "none" ||
      cs.clipPath !== "none" ||
      cs.isolation === "isolate" ||
      cs.mixBlendMode !== "normal" ||
      (cs.willChange !== "auto" && /opacity|transform|filter|perspective/.test(cs.willChange)) ||
      /paint|layout|strict|content/.test(cs.contain) ||
      (cs.zIndex !== "auto" && (cs.position !== "static" || flexItem)) ||
      el.matches('dialog, [popover], [role="dialog"], [role="menu"], [role="listbox"], [role="tooltip"]')
    );
  }

  // Normal flow only: the element and each ancestor below the body must be out of the exclusions.
  function isInNormalFlow(el) {
    for (let a = el; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      if (isStackingContext(a, style(a))) return false;
    }
    return true;
  }

  const hasPaint = (el) => {
    const cs = style(el);
    return (
      hasOwnText(el) ||
      /^(IMG|SVG|CANVAS|VIDEO|INPUT|BUTTON|SELECT|TEXTAREA)$/i.test(el.tagName) ||
      rgba(cs.backgroundColor)[3] > 0 ||
      cs.backgroundImage !== "none" ||
      ["top", "right", "bottom", "left"].some((s) => parseFloat(cs["border-" + s + "-width"]) > 0 && cs["border-" + s + "-style"] !== "none")
    );
  };

  // The nearest ancestor whose overflow clip hides part of the element's own text, on the axis it clips.
  function clippingAncestor(el) {
    const rects = textRects(el);
    for (let a = el.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      const cs = style(a);
      const clipX = /hidden|clip/.test(cs.overflowX);
      const clipY = /hidden|clip/.test(cs.overflowY);
      if (!clipX && !clipY) continue;
      const box = a.getBoundingClientRect();
      const cut = rects.some(
        (r) => (clipX && (r.left < box.left - TOL || r.right > box.right + TOL)) || (clipY && (r.top < box.top - TOL || r.bottom > box.bottom + TOL)),
      );
      if (cut) return a;
    }
    return null;
  }

  function overlap(els) {
    const out = [];
    const seen = new Set();
    const items = [];
    for (const el of els) {
      const interactive = el.matches(INTERACTIVE);
      if (!interactive && !hasOwnText(el)) continue;
      if (!isInNormalFlow(el)) continue;
      items.push({ el, rects: interactive ? [el.getBoundingClientRect()] : textRects(el) });
    }
    for (let i = 0; i < items.length; i++) {
      for (let j = i + 1; j < items.length; j++) {
        const a = items[i];
        const b = items[j];
        if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
        const hit = a.rects.flatMap((ra) => b.rects.filter((rb) => Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left) > TOL && Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top) > TOL).map((rb) => [ra, rb]))[0];
        if (!hit) continue;
        const w = Math.min(hit[0].right, hit[1].right) - Math.max(hit[0].left, hit[1].left);
        const h = Math.min(hit[0].bottom, hit[1].bottom) - Math.max(hit[0].top, hit[1].top);
        seen.add(a.el).add(b.el);
        out.push({ el: a.el, check: "overlap", measured: "intersects " + selectorOf(b.el) + " by " + px(w) + " x " + px(h), expected: "no intersecting boxes", els: [a.el, b.el] });
      }
    }
    // Text cut off by an ancestor's overflow clip: the clipped part is not hit-testable, so it is measured, not sampled.
    for (const el of els) {
      if (!hasOwnText(el) || seen.has(el) || !isInNormalFlow(el)) continue;
      const clipper = clippingAncestor(el);
      if (clipper) {
        seen.add(el);
        out.push({ el, check: "overlap", measured: "text clipped by " + selectorOf(clipper), expected: "no element clipping text", els: [el, clipper] });
      }
    }
    // Text covered by an element that is not in the flow check above: sampled where the text sits.
    const textItems = els.filter((el) => hasOwnText(el) && style(el).pointerEvents !== "none" && !seen.has(el));
    const home = window.scrollY;
    const step = Math.max(200, window.innerHeight);
    const total = document.documentElement.scrollHeight;
    for (let y = 0; y < total; y += step) {
      window.scrollTo(0, y);
      for (const el of textItems) {
        if (seen.has(el)) continue;
        for (const r of textRects(el).slice(0, 4)) {
          const cx = r.left + r.width / 2;
          const cy = r.top + r.height / 2;
          if (cx < 0 || cy < 0 || cx >= window.innerWidth || cy >= window.innerHeight) continue;
          const top = document.elementsFromPoint(cx, cy).find(hasPaint);
          if (top && top !== el && !el.contains(top) && !top.contains(el) && isInNormalFlow(top)) {
            seen.add(el);
            out.push({ el, check: "overlap", measured: "text covered by " + selectorOf(top), expected: "no element over text", els: [el, top] });
            break;
          }
        }
      }
    }
    window.scrollTo(0, home);
    return out;
  }

  function backgroundBehind(el) {
    const layers = [];
    for (let a = el; a; a = a.parentElement) {
      const cs = style(a);
      if (cs.backgroundImage !== "none") return null;
      const c = rgba(cs.backgroundColor);
      if (c[3] > 0) layers.push(c);
      if (c[3] >= 0.99) break;
    }
    return layers.reduceRight((under, layer) => over(layer, under), [255, 255, 255, 1]);
  }

  function contrast(els) {
    const out = [];
    for (const el of els) {
      if (!hasOwnText(el) || el.closest(':disabled, [aria-disabled="true"]')) continue;
      const cs = style(el);
      const fg = rgba(cs.color);
      const bg = backgroundBehind(el);
      if (!fg || !bg) continue;
      let opacity = 1;
      for (let a = el; a; a = a.parentElement) opacity *= parseFloat(style(a).opacity);
      const text = over([fg[0], fg[1], fg[2], fg[3] * opacity], bg);
      const [hi, lo] = [luminance(text), luminance(bg)].sort((a, b) => b - a);
      const ratio = (hi + 0.05) / (lo + 0.05);
      const size = parseFloat(cs.fontSize);
      const large = size >= 24 || (size >= 18.66 && parseInt(cs.fontWeight, 10) >= 700);
      const limit = large ? 3 : 4.5;
      if (ratio < limit) out.push({ el, check: "contrast", measured: ratio.toFixed(2) + ":1 (" + hex(text) + " on " + hex(bg) + ")", expected: ">= " + limit + ":1" + (large ? " (large text)" : ""), els: [el] });
    }
    return out;
  }

  function targetSize(els) {
    const targets = els.filter((el) => el.matches(INTERACTIVE) && !el.disabled && style(el).opacity !== "0");
    const rect = new Map(targets.map((el) => [el, el.getBoundingClientRect()]));
    const small = (r) => r.width < 24 - 0.01 || r.height < 24 - 0.01;
    const centre = (r) => [r.left + r.width / 2, r.top + r.height / 2];
    const near = (a, b) => {
      const [cx, cy] = centre(a);
      const dx = Math.max(b.left - cx, 0, cx - b.right);
      const dy = Math.max(b.top - cy, 0, cy - b.bottom);
      return Math.hypot(dx, dy) < 12;
    };
    const out = [];
    for (const el of targets) {
      const r = rect.get(el);
      if (!small(r) || (r.width <= 1 && r.height <= 1)) continue;
      if (el.labels && [...el.labels].some((l) => !small(l.getBoundingClientRect()))) continue;
      const block = el.closest("p, li, td, dd, dt, div, section, article, blockquote, h1, h2, h3, h4, h5, h6, span") && el.parentElement;
      if (el.localName === "a" && style(el).display === "inline" && block && ownTextNodes(block).length > 0) continue;
      const crowded = targets.some((other) => {
        if (other === el || other.contains(el) || el.contains(other)) return false;
        const o = rect.get(other);
        if (near(r, o)) return true;
        const [ax, ay] = centre(r);
        const [bx, by] = centre(o);
        return small(o) && Math.hypot(ax - bx, ay - by) < 24;
      });
      if (!crowded) continue;
      out.push({ el, check: "target-size", measured: px(r.width) + " x " + px(r.height), expected: ">= 24px x 24px", els: [el] });
    }
    return out;
  }

  function accessibleName(el) {
    const text = (node) => (node.textContent || "").replace(/\s+/g, " ").trim();
    const label = el.getAttribute("aria-label");
    if (label && label.trim()) return label.trim();
    const by = el.getAttribute("aria-labelledby");
    if (by) {
      const joined = by.split(/\s+/).map((id) => document.getElementById(id)).filter(Boolean).map(text).join(" ").trim();
      if (joined) return joined;
    }
    if (el.localName === "img" && el.alt && el.alt.trim()) return el.alt.trim();
    if (el.labels && [...el.labels].some((l) => text(l))) return "label";
    if (el.localName === "input" && ["button", "submit", "reset"].includes(el.type) && el.value) return el.value;
    if (el.localName === "input" && el.type === "image" && el.alt) return el.alt;
    if (el.getAttribute("title") && el.getAttribute("title").trim()) return el.title.trim();
    if (el.getAttribute("placeholder") && /^(input|textarea)$/.test(el.localName)) return el.getAttribute("placeholder");
    if (text(el)) return text(el);
    const inner = el.querySelector("img[alt]:not([alt=\"\"]), [aria-label], svg title");
    return inner ? inner.getAttribute("alt") || inner.getAttribute("aria-label") || text(inner) : "";
  }

  function a11y(els) {
    const out = [];
    const bad = (el, rule, expected) => out.push({ el, check: "a11y", measured: rule, expected, els: [el] });
    const root = document.documentElement;
    if (!root.getAttribute("lang")) bad(root, "html-lang", "a lang attribute on html");
    if (!document.title.trim()) bad(root, "document-title", "a non-empty title");
    const meta = document.querySelector('meta[name="viewport"]');
    if (meta && /user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*(0|1(\.0*)?)\b/i.test(meta.content)) bad(meta, "meta-viewport", "zoom not disabled");
    const ids = new Map();
    for (const el of document.querySelectorAll("[id]")) {
      if (ids.has(el.id)) bad(el, "duplicate-id", "each id used once");
      ids.set(el.id, el);
    }
    for (const el of els) {
      if (el.closest('[aria-hidden="true"]')) {
        if (el.matches(INTERACTIVE) && el.getAttribute("tabindex") !== "-1") bad(el, "aria-hidden-focus", "no focusable element inside aria-hidden");
        continue;
      }
      if (el.localName === "img" && !el.hasAttribute("alt") && !["presentation", "none"].includes(el.getAttribute("role")) && !accessibleName(el)) bad(el, "image-alt", "an alt attribute");
      else if (el.localName === "svg" && el.getAttribute("role") === "img" && !accessibleName(el)) bad(el, "svg-img-alt", "an accessible name");
      if (/^(select|textarea)$/.test(el.localName) || (el.localName === "input" && !["hidden", "button", "submit", "reset", "image"].includes(el.type))) {
        if (!accessibleName(el)) bad(el, "label", "an accessible name");
      } else if ((el.localName === "button" || el.getAttribute("role") === "button") && !accessibleName(el)) bad(el, "button-name", "an accessible name");
      else if ((el.matches("a[href]") || el.getAttribute("role") === "link") && !accessibleName(el)) bad(el, "link-name", "an accessible name");
      if (/^h[1-6]$/.test(el.localName) && !accessibleName(el)) bad(el, "empty-heading", "heading text");
      if (parseInt(el.getAttribute("tabindex"), 10) > 0) bad(el, "tabindex", "no positive tabindex");
    }
    return out;
  }

  function clipping(els) {
    const out = [];
    for (const el of els) {
      if (el === document.body) continue;
      const cs = style(el);
      if (!/hidden|clip/.test(cs.overflowX + cs.overflowY)) continue;
      if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) {
        out.push({ el, check: "clipping", measured: "content " + el.scrollWidth + "px x " + el.scrollHeight + "px in " + el.clientWidth + "px x " + el.clientHeight + "px", expected: "no clipped content", els: [el] });
      }
    }
    return out;
  }

  const LONG = "The quick brown fox jumps over the lazy dog while this long sentence keeps going so that wrapping is tried at every width. ";
  const UNBREAKABLE = "Pneumonoultramicroscopicsilicovolcanoconiosis_Supercalifragilisticexpialidocious ";
  const NON_LATIN = "日本語のテキスト 한국어 텍스트 مرحبا بالعالم हिन्दी पाठ";

  function stress(rtl) {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const nodes = [];
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const p = n.parentElement;
      if (n.nodeValue.trim() && p && !SKIP_TAGS.has(p.tagName) && p.localName !== "textarea" && style(p).display !== "none") nodes.push(n);
    }
    for (const n of nodes) n.nodeValue = UNBREAKABLE + LONG + NON_LATIN;
    if (rtl) document.documentElement.dir = "rtl";
    styles.clear();
  }

  const MEASURES = {
    offscale: (ctx) => offScale(ctx.sets, [document.documentElement, document.body, ...ctx.els]),
    overflow: (ctx) => overflow(ctx.els, ctx.exceptions),
    overlap: (ctx) => overlap(ctx.els),
    contrast: (ctx) => contrast(ctx.els),
    "target-size": (ctx) => targetSize(ctx.els),
    a11y: (ctx) => a11y(ctx.els),
    clipping: (ctx) => clipping(ctx.els),
  };

  function accepted(finding, exceptions) {
    return exceptions.find((row) => {
      if (row.check.toLowerCase() !== finding.check) return false;
      return finding.els.some((el) => {
        try {
          return el.matches(row.selector);
        } catch (e) {
          return false;
        }
      });
    });
  }

  window.__audit = {
    stress,
    tokens: tokenSet,
    height: () => document.documentElement.scrollHeight,
    // wholePage(selectors) -> the selectors that match every visible element of the page, on a page with
    // more than one. Called once per render on the unstressed page, before the first measure. An invalid
    // selector matches nothing.
    wholePage(selectors) {
      styles.clear();
      const els = visibleElements();
      if (els.length < 2) return [];
      return selectors.filter((selector) => {
        try {
          return els.every((el) => el.matches(selector));
        } catch (e) {
          return false;
        }
      });
    },
    // run({checks, sets, exceptions}) -> findings: plain objects, each marked with the exception row
    // that accepted it, if any. Selectors are built here, while the element is still in the page.
    run({ checks, sets, exceptions }) {
      styles.clear();
      const ctx = { sets, exceptions, els: visibleElements() };
      const found = [];
      for (const name of checks) found.push(...MEASURES[name](ctx));
      return found.map((f) => ({
        check: f.check,
        selector: selectorOf(f.el),
        measured: f.measured,
        expected: f.expected,
        top: Math.max(0, f.el.getBoundingClientRect().top + window.scrollY),
        exception: (accepted(f, exceptions) || {}).reason || null,
      }));
    },
  };
})();
