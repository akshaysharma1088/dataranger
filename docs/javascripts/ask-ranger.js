/* Ask Ranger Zero: a small docs helper for the DataRanger site.
 *
 * It answers from the pages of this site only. It loads the search index that
 * MkDocs already builds (search/search_index.json), ranks the paragraphs
 * against the question in the browser, and shows the best one with a link to
 * the page. There is no language model and no server: nothing typed here
 * leaves the browser.
 */
(() => {
  "use strict";

  const script = document.currentScript;
  const BASE = script ? new URL("..", script.src) : new URL(".", location.href);
  const url = (path) => new URL(path, BASE).href;
  const REPO = "https://github.com/akshaysharma1088/dataranger";
  const STORE = "dr-ask-v1";

  const POSES = {
    idle: "assets/ranger-zero-head.png",
    full: "assets/ranger-zero.png",
    scanning: "assets/ranger-zero-scanning.png",
    verified: "assets/ranger-zero-verified.png",
    "needs-you": "assets/ranger-zero-needs-you.png",
    repairing: "assets/ranger-zero-repairing.png",
  };

  /* What Ranger Zero says when someone lands on a page: one line per page,
   * shown once per visit in a speech bubble beside him. Keys are page paths
   * under the site root. Every line must be true of the page it sits on. */
  const GREETINGS = {
    "": "Your pipeline is green. Is your data right? Ask me.",
    "getting-started/": "Two commands and you have a report. Stuck? Ask me.",
    "playground/": "Pick a broken table and watch me decide. Questions?",
    "guide/": "Lots to read here. Tell me what you need and I'll find it.",
    "snowflake/": "Three read-only SELECTs. I never touch your tables.",
    "dbt/": "I read your manifest. I don't run dbt.",
    "automation/": "Want me on patrol every morning? Ask me how.",
    "mcp/": "Your agent can ask me before it trusts a table.",
    "benchmarks/": "Under 1% wrong fixes on the benchmark. Ask me how that was measured.",
    "research/": "Want to cite or reproduce the results? Ask me.",
    "privacy/": "Nothing leaves your machine. Ask me what I read.",
    "community/": "Trying a pilot? Ask me where to start.",
    "faq/": "Not on the list? Ask me.",
  };
  const GREETING_DEFAULT = "Ask me anything about DataRanger.";
  const LABEL = "Ask Ranger Zero";

  const STARTERS = [
    "What is DataRanger?",
    "How do I install it?",
    "Does it change my data?",
    "Does it work with Snowflake?",
    "Do I need an LLM?",
  ];

  /* Questions people ask in words the docs do not use. Each entry points at
   * the section that answers it; the text shown still comes from the page. */
  const INTENTS = [
    { re: /^(what('?s| is)|tell me about|explain|describe)\s+(data\s?ranger|this( tool| project)?|it)\b|^data\s?ranger\??$/i,
      loc: ["#your-pipeline-recovered-is-your-data-actually-correct", "#a-patrol-not-another-alert"] },
    { re: /\b(change|modif\w*|overwrit\w*|alter|touch|write to|delete|updat\w*)\b.*\b(data|tables?|warehouse|database|rows?)\b/i,
      loc: ["faq/"], find: /overwrite/i },
    { re: /\b(llm|language model|api key|gpt|openai)\b/i, loc: ["faq/"], find: /LLM or API key/i },
    { re: /\b(free|price|pricing|cost|paid|licen[sc]e|open source)\b/i, loc: ["faq/"], find: /^Is DataRanger free/i },
    { re: /\b(support(s|ed)?|work with|compatible|which (warehouses?|databases?)|requirements?|python version)\b/i,
      loc: ["faq/"], find: /^What does it work with/i, weak: true },
    { re: /\b(accura\w*|how (well|good)|results?|silent harm|reliable)\b/i, loc: ["faq/"], find: /^How well does it work/i, weak: true },
    { re: /\bwho (made|built|created|wrote|maintains|is behind)\b|\b(author|maintainer|creator)s?\b/i,
      loc: ["faq/"], find: /^Who maintains it/i },
    { re: /\b(compare|versus|vs\.?|alternative|different from|great expectations|monte carlo|soda)\b/i,
      loc: ["guide/#how-dataranger-compares"] },
    { re: /\b(telemetry|tracking|phone home|usage data)\b/i, loc: ["privacy/#what-data-leaves-your-machine"], find: /^No telemetry/i },
    { re: /\b(privacy|private|leaves? my machine|send (my )?data|data sent|safe|secure|security)\b/i,
      loc: ["privacy/#what-data-leaves-your-machine"], find: /^Patrols run three read-only/i },
    { re: /\b(contribut\w*|pull request|open an issue|report a bug)\b/i, loc: ["community/#contribute"] },
    { re: /\b(cite|citation|doi|zenodo)\b/i, loc: ["research/"], find: /^Archive/i },
    { re: /\bescalat\w*\b/i, loc: ["guide/#the-patrol-loop"] },
    { re: /\b(github actions?|ci|cron)\b/i, loc: ["automation/#github-action"], weak: true },
    { re: /\bairflow\b/i, loc: ["automation/#airflow"], weak: true },
    { re: /\bdocker\b/i, loc: ["mcp/#docker"], weak: true },
    { re: /\b(mcp|claude|cursor|ai agents?)\b/i, loc: ["mcp/#use-it-from-an-ai-agent-mcp"], weak: true },
    { re: /\bsnowflake\b/i, loc: ["snowflake/"], weak: true },
    { re: /\bdbt\b/i, loc: ["dbt/#dbt"], weak: true },
    { re: /\brunbooks?\b/i, loc: ["guide/#your-runbooks-next-to-the-incident"], weak: true },
    { re: /\b(playbook|month end|quarter end)\b/i, loc: ["guide/#your-own-rules-for-when-to-ask-a-person"], weak: true },
    { re: /\b(pilot|evaluate|my team)\b/i, loc: ["community/#try-a-read-only-pilot"] },
    { re: /\bhow (does|do) (it|data\s?ranger|a patrol|patrols?) work|\bwhat does (it|a patrol) do\b|^what('?s| is) a patrol\b|\bpatrol loop\b|\bhow is it (being )?used\b/i,
      loc: ["guide/#the-patrol-loop"] },
    { re: /\b(install\w*|set ?up|get(ting)? started|quick ?start|try it|how (do|can) i (use|run|start) (it|data\s?ranger)\??$|how to (use|run|start) (it|data\s?ranger)\??$)/i,
      loc: ["getting-started/#see-it-in-a-minute"] },
  ];

  const SMALL_TALK = [
    { re: /^(hi|hello|hey|yo|namaste|good (morning|afternoon|evening))\b[\s!.]*$/i,
      say: "Hello. I am Ranger Zero. Ask me about installing DataRanger, running a patrol, Snowflake, dbt, or what a patrol does with your data." },
    { re: /\b(who|what) are you\b|\bare you (an? )?(ai|bot|llm|human|chatgpt|real)\b|\byour name\b/i,
      say: "I am Ranger Zero, the DataRanger mascot. I am not a language model. I search this site's pages in your browser and show you the passage that fits best, so I can only repeat what the docs say." },
    { re: /^(thanks|thank you|thx|ty|cool|great|nice|ok|okay)\b[\s!.]*$/i,
      say: "Any time. Happy patrolling." },
    { re: /^(bye|goodbye|see you)\b[\s!.]*$/i, say: "Goodbye. Check the data, not only the job status." },
  ];

  const STOP = new Set(("a an and are as at be been but by can could did do does for from had has have how i if in into is it its " +
    "me my of on or our should so that the their them then there these they this to was we were what when where which who why " +
    "will with would you your about any dataranger tell please need want get use using used work works not no yes s t").split(" "));

  const SYNONYMS = {
    install: ["pip"], setup: ["install", "pip"], start: ["demo"], begin: ["demo"],
    price: ["mit", "open", "source"], cost: ["mit", "open", "source"], free: ["mit", "open", "source"],
    paid: ["mit", "open", "source"], license: ["mit"], licence: ["mit", "license"],
    llm: ["language", "model"], gpt: ["language", "model", "llm"], openai: ["language", "model", "llm"],
    ai: ["language", "model", "llm", "agent"], key: ["api"],
    change: ["overwrite", "modified"], modify: ["overwrite", "modified"],
    write: ["overwrite", "modified"], touch: ["overwrite", "modified"], delete: ["overwrite", "modified"],
    safe: ["overwrite", "read"], windows: ["recognized"], error: ["recognized"],
    warehouse: ["snowflake", "duckdb"], database: ["duckdb", "snowflake"], bigquery: ["bigquery"],
    schedule: ["scheduled", "cron"], alert: ["incident"], bug: ["issue"],
    accuracy: ["benchmark", "harm"], results: ["benchmark"], proof: ["benchmark", "evidence"],
    create: ["write", "totals"], make: ["write"], generate: ["write"], build: ["write"],
    duplicate: ["duplicates", "duplicate"], missing: ["missing"], fix: ["repair", "fix"], repair: ["fix", "repair"],
  };

  const stem = (w) => {
    if (w.length > 4 && w.endsWith("ies")) return w.slice(0, -3) + "y";
    if (w.length > 5 && w.endsWith("ing")) return w.slice(0, -3);
    if (w.length > 4 && w.endsWith("ed")) return w.slice(0, -2);
    if (w.length > 3 && w.endsWith("s") && !w.endsWith("ss")) return w.slice(0, -1);
    return w;
  };
  const words = (text) => (text.toLowerCase().match(/[a-z0-9_]+/g) || []);
  const tokens = (text) => words(text).filter((w) => !STOP.has(w)).map(stem);

  /* ---------- knowledge: sections and passages from the search index ---------- */

  let knowledge = null;

  const blocksOf = (html) => {
    const doc = new DOMParser().parseFromString("<div>" + html + "</div>", "text/html");
    const out = [];
    const clean = (s) => s.replace(/\s+/g, " ").trim();
    doc.body.firstChild.childNodes.forEach((node) => {
      if (node.nodeType === 3) {
        /* Loose text outside any paragraph is page furniture (the home
         * page's metric tiles), not something to quote as an answer. */
        return;
      }
      const tag = node.nodeName.toLowerCase();
      if (tag === "pre") {
        const t = node.textContent.replace(/\n+$/, "");
        if (t.trim()) out.push({ kind: "pre", text: t });
      } else if (tag === "ul" || tag === "ol") {
        const group = out.length;
        node.querySelectorAll(":scope > li").forEach((li) => {
          const t = clean(li.textContent);
          if (t) out.push({ kind: "li", text: t, group, ordered: tag === "ol" });
        });
      } else {
        const t = clean(node.textContent);
        if (t) out.push({ kind: "p", text: t });
      }
    });
    return out;
  };

  const build = (index) => {
    const pageTitle = {};
    index.docs.forEach((d) => { if (!d.location.includes("#")) pageTitle[d.location] = d.title.replace(/<[^>]+>/g, ""); });
    const sections = [];
    const passages = [];
    index.docs.forEach((d) => {
      const page = d.location.split("#")[0];
      const section = {
        loc: d.location,
        title: d.title.replace(/<[^>]+>/g, ""),
        page: pageTitle[page] || "Home",
        blocks: blocksOf(d.text || ""),
      };
      if (!section.blocks.length) return;
      section.titleTokens = new Set(tokens(section.title + " " + section.page));
      sections.push(section);
      section.blocks.forEach((b, i) => {
        if (b.kind === "pre") return;
        if (b.text.length < 25 && !/[.?!]$/.test(b.text)) return;
        let text = b.text;
        const next = section.blocks[i + 1];
        const prev = section.blocks[i - 1];
        if (next && next.kind === "pre") text += " " + next.text;
        else if (i === 1 && prev && prev.kind === "pre") text += " " + prev.text;
        const tk = tokens(text);
        const tf = {};
        tk.forEach((t) => { tf[t] = (tf[t] || 0) + 1; });
        passages.push({ section, i, tf, len: tk.length });
      });
    });
    const df = {};
    passages.forEach((p) => {
      const seen = new Set([...Object.keys(p.tf), ...p.section.titleTokens]);
      seen.forEach((t) => { df[t] = (df[t] || 0) + 1; });
    });
    const avg = passages.reduce((s, p) => s + p.len, 0) / Math.max(1, passages.length);
    return { sections, passages, df, avg, byLoc: Object.fromEntries(sections.map((s) => [s.loc, s])) };
  };

  const load = () => {
    if (!knowledge) {
      knowledge = fetch(url("search/search_index.json"))
        .then((r) => { if (!r.ok) throw new Error("index " + r.status); return r.json(); })
        .then(build)
        .catch((e) => { knowledge = null; throw e; });
    }
    return knowledge;
  };

  /* ---------- answering ---------- */

  const LIMIT = 620;

  const clip = (text, n) => {
    if (text.length <= n) return text;
    const cut = text.slice(0, n);
    const stop = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("? "));
    return (stop > n * 0.5 ? cut.slice(0, stop + 1) : cut.replace(/\s+\S*$/, "")) + " …";
  };

  const codeBlock = (text) => {
    const lines = text.split("\n");
    return { kind: "pre", text: lines.length > 12 ? lines.slice(0, 12).join("\n") + "\n# … more on the page" : text };
  };

  /* The blocks to show for a passage: the paragraph, the code that goes with
   * it, and the rest of a short list when the hit is one item of it. */
  const around = (section, i) => {
    const b = section.blocks[i];
    const out = [];
    if (b.kind === "li") {
      const items = section.blocks.filter((x) => x.kind === "li" && x.group === b.group);
      const total = items.reduce((s, x) => s + x.text.length, 0);
      if (items.length <= 6 && total <= 900) {
        const lead = section.blocks[b.group - 1];
        if (lead && lead.kind === "p" && lead.text.length < 200) out.push({ kind: "p", text: lead.text });
        out.push({ kind: b.ordered ? "ol" : "ul", items: items.map((x) => x.text) });
        return out;
      }
      out.push({ kind: "p", text: clip(b.text, LIMIT) });
      return out;
    }
    const prev = section.blocks[i - 1];
    const next = section.blocks[i + 1];
    if (i === 1 && prev && prev.kind === "pre" && !(next && next.kind === "pre")) out.push(codeBlock(prev.text));
    out.push({ kind: "p", text: clip(b.text, LIMIT) });
    if (next && next.kind === "pre") out.push(codeBlock(next.text));
    else if (/:$/.test(b.text) && next && next.kind === "p") out.push({ kind: "p", text: clip(next.text, LIMIT - b.text.length) });
    return out;
  };

  const opening = (section) => {
    const first = section.blocks.findIndex((b) => b.kind !== "pre");
    if (first < 0) return [codeBlock(section.blocks[0].text)];
    const out = around(section, first);
    const used = out.reduce((s, b) => s + (b.text ? b.text.length : 0), 0);
    const after = section.blocks[first + 1];
    if (out.length === 1 && used < 260 && after && after.kind === "li") out.push(...around(section, first + 1).filter((b) => b.kind !== "p"));
    return out;
  };

  const source = (section) => ({
    href: url(section.loc),
    label: section.page === section.title ? section.page : section.page + " › " + section.title,
  });

  const rank = (k, question) => {
    const base = [...new Set(tokens(question))];
    if (!base.length) return [];
    const alt = {};
    words(question).forEach((w) => {
      const list = SYNONYMS[w] || SYNONYMS[stem(w)];
      if (list) alt[stem(w)] = list.map(stem).filter((t) => !base.includes(t));
    });
    const N = k.passages.length;
    const idf = (t) => Math.log(1 + (N - (k.df[t] || 0) + 0.5) / ((k.df[t] || 0) + 0.5));
    /* A word the docs never use still counts in the total, so a question
     * mostly made of such words is not answered from the one word that hit. */
    const weight = base.reduce((s, t) => s + idf(t), 0);
    const scored = [];
    k.passages.forEach((p) => {
      let score = 0;
      let covered = 0;
      const term = (t, w) => {
        const f = p.tf[t] || 0;
        let s = 0;
        if (f) s += idf(t) * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * p.len / k.avg));
        if (p.section.titleTokens.has(t)) s += idf(t) * 0.9;
        score += s * w;
        return s > 0;
      };
      base.forEach((t) => {
        let hit = term(t, 1);
        (alt[t] || []).forEach((a) => { if (term(a, 0.45)) hit = true; });
        if (hit) covered += idf(t);
      });
      if (p.section.loc === "faq/") score *= 1.25;
      if (score > 0) scored.push({ p, score, cover: weight ? covered / weight : 0 });
    });
    scored.sort((a, b) => b.score - a.score);
    return scored;
  };

  const answer = (k, question) => {
    const q = question.trim();
    for (const s of SMALL_TALK) if (s.re.test(q)) return { pose: "idle", blocks: [{ kind: "p", text: s.say }] };

    const ranked = rank(k, q);
    const related = (skip) => {
      const seen = new Set(skip);
      const out = [];
      for (const r of ranked) {
        if (seen.has(r.p.section.loc)) continue;
        seen.add(r.p.section.loc);
        out.push(source(r.p.section));
        if (out.length === 2) break;
      }
      return out;
    };

    /* The best passage that covers at least half of what was asked. */
    const top = ranked.find((r) => r.cover >= 0.5 && r.score >= 2.2);
    const confident = Boolean(top);

    for (const intent of INTENTS) {
      if (!intent.re.test(q)) continue;
      const hit = intent.loc.map((l) => k.byLoc[l]).filter(Boolean);
      if (!hit.length) continue;
      /* A topic word alone ("snowflake") opens that page. With more words
       * ("snowflake grants") the best paragraph of the page is the answer,
       * and for a weak intent the best paragraph anywhere may win. */
      const inside = ranked.find((r) => hit.includes(r.p.section) && r.cover >= 0.99) ||
        ranked.find((r) => hit.includes(r.p.section) && r.cover >= 0.6);
      if (intent.weak && confident && top.cover >= 0.99 && !hit.includes(top.p.section) && !(inside && inside.cover >= 0.99)) break;
      let blocks;
      let main = hit[0];
      const at = intent.find ? main.blocks.findIndex((b) => intent.find.test(b.text)) : -1;
      if (at >= 0) blocks = around(main, at);
      else if (intent.find) continue;
      else if (intent.weak && inside && tokens(q).length > 1) { blocks = around(inside.p.section, inside.p.i); main = inside.p.section; }
      else blocks = hit.flatMap((s, n) => (n ? opening(s).filter((b) => b.kind !== "p") : opening(s)));
      return { pose: "verified", blocks, from: source(main), more: related(hit.map((s) => s.loc)) };
    }

    if (!confident) {
      return {
        pose: "needs-you",
        blocks: [{ kind: "p", text: "I could not find that in the docs, so I will not guess. Try other words, or ask the maintainers." }],
        more: [
          { href: url("faq/"), label: "FAQ" },
          { href: REPO + "/issues", label: "Ask on GitHub" },
          ...related([]).slice(0, 1),
        ],
      };
    }
    return {
      pose: "verified",
      blocks: around(top.p.section, top.p.i),
      from: source(top.p.section),
      more: related([top.p.section.loc]),
    };
  };

  /* ---------- interface ---------- */

  const el = (tag, attrs = {}, ...kids) => {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([key, value]) => {
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else node.setAttribute(key, value);
    });
    kids.forEach((kid) => node.append(kid));
    return node;
  };

  const save = (state) => { try { sessionStorage.setItem(STORE, JSON.stringify(state)); } catch (e) { /* storage is optional */ } };
  const restore = () => { try { return JSON.parse(sessionStorage.getItem(STORE)) || {}; } catch (e) { return {}; } };

  const init = () => {
    if (document.getElementById("dr-ask")) return;
    const state = Object.assign({ open: false, log: [] }, restore());
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    /* The corner mascot is the flat artwork given depth: the same picture is
     * stacked twice, the upper copy cut to the hat and set forward, so the
     * hat moves against the body as the figure turns toward the pointer. */
    const figure = el("span", { class: "dr-ask__figure" },
      el("img", { class: "dr-ask__layer", src: url(POSES.full), alt: "", width: "343", height: "380" }),
      el("img", { class: "dr-ask__layer dr-ask__layer--hat", src: url(POSES.full), alt: "", width: "343", height: "380" }));
    const stage = el("span", { class: "dr-ask__stage" },
      el("span", { class: "dr-ask__float" }, el("span", { class: "dr-ask__sway" }, figure)),
      el("span", { class: "dr-ask__shadow" }));
    const hint = el("span", { class: "dr-ask__hint", text: LABEL });
    const launcher = el("button", {
      class: "dr-ask__launcher", type: "button", "aria-expanded": "false", "aria-controls": "dr-ask-panel",
      "aria-label": "Ask Ranger Zero about the docs",
    }, stage, hint);

    const pose = el("img", { class: "dr-ask__pose", src: url(POSES.idle), alt: "" });
    const poseBox = el("span", { class: "dr-ask__posebox" }, pose);
    const close = el("button", { class: "dr-ask__close", type: "button", "aria-label": "Close" }, "×");
    const head = el("div", { class: "dr-ask__head" }, poseBox,
      el("div", {}, el("strong", { text: "Ranger Zero" }), el("span", { text: "Answers from these docs" })), close);
    const log = el("div", { class: "dr-ask__log", role: "log", "aria-live": "polite" });
    const input = el("input", {
      type: "text", id: "dr-ask-input", autocomplete: "off", maxlength: "200",
      placeholder: "Ask about DataRanger", "aria-label": "Your question",
    });
    const form = el("form", { class: "dr-ask__form" }, input, el("button", { type: "submit", text: "Ask" }));
    const note = el("p", { class: "dr-ask__note", text: "Searches this site in your browser. Nothing you type is sent anywhere." });
    const panel = el("div", { class: "dr-ask__panel", id: "dr-ask-panel", role: "dialog", "aria-label": "Ask Ranger Zero", hidden: "" },
      head, log, form, note);
    const root = el("div", { class: "dr-ask", id: "dr-ask" }, panel, launcher);
    document.body.append(root);

    Object.values(POSES).forEach((p) => { new Image().src = url(p); });

    const setPose = (name) => {
      pose.dataset.pose = name;
      pose.src = url(POSES[name] || POSES.idle);
      pose.classList.remove("dr-ask__pose--pop");
      void pose.offsetWidth;
      pose.classList.add("dr-ask__pose--pop");
    };

    const scroll = () => { log.scrollTop = log.scrollHeight; };

    const renderBlocks = (blocks) => blocks.map((b) => {
      if (b.kind === "pre") return el("pre", {}, el("code", { text: b.text }));
      if (b.kind === "ul" || b.kind === "ol") return el(b.kind, {}, ...b.items.map((t) => el("li", { text: t })));
      return el("p", { text: b.text });
    });

    const addUser = (text) => { log.append(el("div", { class: "dr-ask__msg dr-ask__msg--you" }, el("p", { text }))); scroll(); };

    const addBot = (reply) => {
      const msg = el("div", { class: "dr-ask__msg dr-ask__msg--bot" }, ...renderBlocks(reply.blocks));
      if (reply.from) msg.append(el("p", { class: "dr-ask__from" }, "From ", el("a", { href: reply.from.href, text: reply.from.label })));
      if (reply.more && reply.more.length) {
        msg.append(el("p", { class: "dr-ask__more" }, "Also see: ",
          ...reply.more.flatMap((m, n) => (n ? [", "] : []).concat(el("a", { href: m.href, text: m.label })))));
      }
      log.append(msg);
      /* Keep the start of a long answer in view rather than its end. */
      log.scrollTop = Math.max(0, msg.offsetTop - 8);
    };

    const starters = () => {
      const row = el("div", { class: "dr-ask__chips" });
      STARTERS.forEach((q) => {
        const chip = el("button", { type: "button", text: q });
        chip.addEventListener("click", () => ask(q));
        row.append(chip);
      });
      return row;
    };

    const welcome = () => {
      log.append(el("div", { class: "dr-ask__msg dr-ask__msg--bot" },
        el("p", { text: "I am Ranger Zero. Ask me how to install DataRanger, what a patrol does, or how it fits Snowflake and dbt. I answer from this site's pages." })),
      starters());
    };

    let busy = false;
    const ask = (question) => {
      const q = question.trim();
      if (!q || busy) return;
      busy = true;
      input.value = "";
      log.querySelectorAll(".dr-ask__chips").forEach((c) => c.remove());
      addUser(q);
      setPose("scanning");
      pose.classList.add("dr-ask__pose--busy");
      const dots = el("div", { class: "dr-ask__msg dr-ask__msg--bot dr-ask__dots", "aria-label": "Looking" },
        el("span"), el("span"), el("span"));
      log.append(dots);
      scroll();
      const wait = new Promise((done) => setTimeout(done, reduced ? 0 : 550));
      Promise.all([load(), wait])
        .then(([k]) => answer(k, q))
        .catch(() => ({
          pose: "needs-you",
          blocks: [{ kind: "p", text: "I could not load the docs index. Use the search box at the top of the page instead." }],
        }))
        .then((reply) => {
          dots.remove();
          pose.classList.remove("dr-ask__pose--busy");
          setPose(reply.pose);
          addBot(reply);
          state.log.push({ q, reply });
          state.log = state.log.slice(-12);
          save(state);
          busy = false;
        });
    };

    const open = (focus) => {
      state.open = true;
      panel.hidden = false;
      root.classList.add("dr-ask--open");
      launcher.setAttribute("aria-expanded", "true");
      if (!log.childElementCount) {
        welcome();
        state.log.forEach((item) => { addUser(item.q); addBot(item.reply); });
        if (state.log.length) {
          log.querySelectorAll(".dr-ask__chips").forEach((c) => c.remove());
          scroll();
        }
      }
      load().catch(() => {});
      if (focus) input.focus();
      save(state);
    };

    const shut = () => {
      state.open = false;
      panel.hidden = true;
      root.classList.remove("dr-ask--open");
      launcher.setAttribute("aria-expanded", "false");
      save(state);
    };

    launcher.addEventListener("click", () => { if (state.open) shut(); else open(true); });
    close.addEventListener("click", () => { shut(); launcher.focus(); });
    form.addEventListener("submit", (e) => { e.preventDefault(); ask(input.value); });
    root.addEventListener("keydown", (e) => { if (e.key === "Escape" && state.open) { shut(); launcher.focus(); } });

    /* Turn the mascot toward the pointer. Skipped for touch screens and for
     * people who asked for less motion; the slow idle sway covers those. */
    const fine = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    if (fine && !reduced) {
      let frame = 0;
      let last = null;
      const turn = () => {
        frame = 0;
        const target = state.open ? poseBox : stage;
        const box = target.getBoundingClientRect();
        if (!box.width) return;
        const dx = (last.clientX - (box.left + box.width / 2)) / window.innerWidth;
        const dy = (last.clientY - (box.top + box.height / 2)) / window.innerHeight;
        const clamp = (v) => Math.max(-1, Math.min(1, v));
        root.style.setProperty("--dr-ry", (clamp(dx * 2.2) * 24).toFixed(1) + "deg");
        root.style.setProperty("--dr-rx", (clamp(-dy * 2.2) * 14).toFixed(1) + "deg");
      };
      window.addEventListener("pointermove", (e) => {
        last = e;
        root.classList.add("dr-ask--tracking");
        if (!frame) frame = requestAnimationFrame(turn);
      }, { passive: true });
      document.addEventListener("pointerleave", () => {
        root.classList.remove("dr-ask--tracking");
        root.style.setProperty("--dr-ry", "0deg");
        root.style.setProperty("--dr-rx", "0deg");
      });
    }

    /* The landing line: said once per page per visit, a moment after the
     * page settles, and withdrawn after a few seconds or at the first scroll
     * or key press. Not said when the chat is open or motion is reduced. */
    const greet = () => {
      if (state.open || reduced) return;
      const page = location.pathname.startsWith(BASE.pathname) ? location.pathname.slice(BASE.pathname.length).replace(/index\.html$/, "") : null;
      if (page === null) return;
      state.greeted = state.greeted || [];
      if (state.greeted.includes(page)) return;
      let timer = 0;
      const hush = () => {
        clearTimeout(timer);
        window.removeEventListener("scroll", hush);
        window.removeEventListener("keydown", hush);
        root.classList.remove("dr-ask--talking");
        hint.textContent = LABEL;
      };
      setTimeout(() => {
        if (state.open) return;
        state.greeted.push(page);
        save(state);
        hint.textContent = GREETINGS[page] || GREETING_DEFAULT;
        root.classList.add("dr-ask--talking");
        timer = setTimeout(hush, 6500);
        window.addEventListener("scroll", hush, { passive: true, once: true });
        window.addEventListener("keydown", hush, { once: true });
        launcher.addEventListener("click", hush, { once: true });
      }, 1100);
    };

    if (state.open) open(false);
    else greet();
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
