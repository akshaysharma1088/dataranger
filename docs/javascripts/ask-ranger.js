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

  /* Ranger Zero, drawn in parts so each can move on its own: hat, face,
   * eyes, arms, badge, feet. The expressions (happy eyes, the worried mouth,
   * the magnifying glass, the "!" on the badge) are all in the drawing and
   * are switched on by the stylesheet from the pose name. */
  const RANGER = `<svg class="rz" viewBox="0 -12 200 234" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">
  <defs>
    <radialGradient id="%ID%-body" cx="36%" cy="28%" r="80%">
      <stop offset="0" stop-color="#86dcae"/><stop offset=".55" stop-color="#5fc691"/><stop offset="1" stop-color="#3b9f71"/>
    </radialGradient>
    <radialGradient id="%ID%-limb" cx="35%" cy="28%" r="80%">
      <stop offset="0" stop-color="#8fe0b5"/><stop offset=".6" stop-color="#5fc691"/><stop offset="1" stop-color="#3a9c6e"/>
    </radialGradient>
    <linearGradient id="%ID%-hat" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffd768"/><stop offset=".6" stop-color="#fdc440"/><stop offset="1" stop-color="#e9a41f"/>
    </linearGradient>
    <linearGradient id="%ID%-brim" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffd25a"/><stop offset="1" stop-color="#eaa622"/>
    </linearGradient>
    <linearGradient id="%ID%-badge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#ffdc73"/><stop offset="1" stop-color="#f0ad25"/>
    </linearGradient>
    <radialGradient id="%ID%-glass" cx="35%" cy="30%" r="75%">
      <stop offset="0" stop-color="#f2fff8"/><stop offset="1" stop-color="#a9ecc9"/>
    </radialGradient>
  </defs>
  <g class="rz-all" stroke="#053a28" stroke-width="5" stroke-linejoin="round" stroke-linecap="round">
    <g class="rz-legs">
      <ellipse class="rz-foot rz-foot--l" cx="76" cy="200" rx="24" ry="14" fill="url(#%ID%-limb)"/>
      <ellipse class="rz-foot rz-foot--r" cx="130" cy="200" rx="24" ry="14" fill="url(#%ID%-limb)"/>
    </g>
    <g class="rz-arm rz-arm--l">
      <path d="M52 128 Q30 126 22 142" fill="none" stroke-width="15"/>
      <path d="M52 128 Q30 126 22 142" fill="none" stroke="#5fc691" stroke-width="7"/>
      <circle cx="30" cy="152" r="21" fill="url(#%ID%-limb)"/>
    </g>
    <g class="rz-arm rz-arm--r">
      <path d="M158 128 Q176 122 178 134" fill="none" stroke-width="15"/>
      <path d="M158 128 Q176 122 178 134" fill="none" stroke="#5fc691" stroke-width="7"/>
      <circle cx="176" cy="138" r="19" fill="url(#%ID%-limb)"/>
    </g>
    <g class="rz-body">
      <rect class="rz-ear" x="33" y="88" width="16" height="30" rx="7" fill="#48ad7d"/>
      <rect class="rz-ear" x="162" y="86" width="14" height="28" rx="7" fill="#48ad7d"/>
      <path d="M104 58 C146 56 172 86 170 128 C169 168 146 192 106 192 C66 192 42 168 42 128 C42 88 64 60 104 58 Z" fill="url(#%ID%-body)"/>
      <g stroke="none">
        <path d="M58 104 C62 86 74 74 90 68" fill="none" stroke="#b9f0d2" stroke-width="5" opacity=".55"/>
        <rect x="56" y="150" width="17" height="5" rx="2.5" fill="#c9f7de"/>
        <rect x="58" y="161" width="17" height="5" rx="2.5" fill="#c9f7de"/>
        <rect x="141" y="150" width="15" height="5" rx="2.5" fill="#c9f7de"/>
        <rect x="139" y="161" width="15" height="5" rx="2.5" fill="#c9f7de"/>
      </g>
    </g>
    <g class="rz-badge">
      <path d="M108 128 L132 152 L108 176 L84 152 Z" fill="url(#%ID%-badge)"/>
      <path d="M108 139 L121 152 L108 165 L95 152 Z" fill="#0a3d2a" stroke="none"/>
      <path class="rz-check" d="M101 152 L106 157 L115 147" fill="none" stroke="#f4fff9" stroke-width="4"/>
      <g class="rz-bang" stroke="#ffdc73" stroke-width="4"><path d="M108 145 L108 154" fill="none"/><circle cx="108" cy="160" r=".6" fill="#ffdc73"/></g>
    </g>
    <g class="rz-face">
      <g stroke="none">
        <ellipse cx="68" cy="112" rx="9" ry="4.5" fill="#d0f1d9" opacity=".9"/>
        <ellipse cx="148" cy="110" rx="9" ry="4.5" fill="#d0f1d9" opacity=".9"/>
      </g>
      <g class="rz-brows" fill="none" stroke-width="4">
        <path d="M76 87 L92 83"/><path d="M124 83 L140 87"/>
      </g>
      <g class="rz-eyes" stroke="none">
        <g class="rz-eye"><ellipse cx="86" cy="98" rx="8.5" ry="10.5" fill="#06261b"/><circle class="rz-glint" cx="89" cy="94" r="3.2" fill="#fff"/></g>
        <g class="rz-eye"><ellipse cx="134" cy="96" rx="8.5" ry="10.5" fill="#06261b"/><circle class="rz-glint" cx="137" cy="92" r="3.2" fill="#fff"/></g>
      </g>
      <g class="rz-eyes-happy" fill="none" stroke-width="5">
        <path d="M77 100 Q86 88 95 100"/><path d="M125 98 Q134 86 143 98"/>
      </g>
      <g class="rz-mouth">
        <path class="rz-smile" d="M97 111 Q110 115 125 109 Q124 127 111 127 Q99 127 97 111 Z" fill="#0a2f22" stroke-width="3.5"/>
        <path class="rz-tongue" d="M104 121 Q111 114 119 120 Q116 125 111 125 Q106 125 104 121 Z" fill="#f59469" stroke="none"/>
        <path class="rz-hmm" d="M102 116 Q107 111 112 116 Q117 121 122 116" fill="none" stroke-width="4"/>
      </g>
    </g>
    <g class="rz-hatpos" transform="translate(0 -9) rotate(-3 100 60)"><g class="rz-hat">
      <g class="rz-sparks" stroke="#fdc440" stroke-width="5" fill="none">
        <path d="M8 32 L20 35"/><path d="M17 14 L27 23"/><path d="M36 5 L39 16"/>
      </g>
      <path d="M8 70 C8 52 52 40 100 40 C150 40 194 50 194 66 C194 82 150 88 100 88 C50 90 8 88 8 70 Z" fill="url(#%ID%-brim)"/>
      <path d="M52 58 C54 30 66 8 84 6 C96 4 100 12 108 10 C124 4 140 14 146 34 C149 44 150 52 150 58 C120 70 80 70 52 58 Z" fill="url(#%ID%-hat)"/>
      <path d="M53 44 C84 54 120 54 148 42 C150 48 150 54 150 58 C120 70 80 70 52 58 C52 53 52 48 53 44 Z" fill="#09402b"/>
      <g class="rz-leds" stroke="none" fill="#eafdf3">
        <rect class="rz-led" x="107" y="49" width="5" height="11" rx="2.5"/>
        <rect class="rz-led" x="116" y="48" width="5" height="11" rx="2.5"/>
        <rect class="rz-led" x="125" y="46.5" width="5" height="11" rx="2.5"/>
      </g>
      <path d="M26 64 C40 56 48 54 50 54" fill="none" stroke="#ffe9a6" stroke-width="4" opacity=".7"/>
    </g></g>
    <g class="rz-lens">
      <path d="M176 136 L172 122" fill="none" stroke-width="9"/>
      <path d="M176 136 L172 122" fill="none" stroke="#e9a41f" stroke-width="4"/>
      <circle cx="168" cy="104" r="18" fill="url(#%ID%-glass)" stroke-width="6"/>
      <path d="M159 98 Q163 91 171 92" fill="none" stroke="#fff" stroke-width="3"/>
    </g>
  </g>
</svg>`;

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

    /* RANGER is a constant in this file, never page or user content. */
    const ranger = (id) => {
      const box = el("span", { class: "dr-ask__ranger" });
      box.innerHTML = RANGER.replace(/%ID%/g, id);
      return box;
    };
    const stage = el("span", { class: "dr-ask__stage" },
      el("span", { class: "dr-ask__shadow" }),
      el("span", { class: "dr-ask__float" }, ranger("rza")));
    const hint = el("span", { class: "dr-ask__hint", text: LABEL });
    const launcher = el("button", {
      class: "dr-ask__launcher", type: "button", "aria-expanded": "false", "aria-controls": "dr-ask-panel",
      "aria-label": "Ask Ranger Zero about the docs",
    }, stage, hint);
    const tuck = el("button", { class: "dr-ask__tuck", type: "button", "aria-label": "Hide Ranger Zero" }, "×");

    const pose = ranger("rzb");
    pose.classList.add("dr-ask__pose");
    pose.dataset.pose = "idle";
    pose.querySelector("svg").setAttribute("viewBox", "14 -12 178 178");
    const poseBox = pose;
    const close = el("button", { class: "dr-ask__close", type: "button", "aria-label": "Close" }, "×");
    const sound = el("button", { class: "dr-ask__sound", type: "button", "aria-pressed": "true", "aria-label": "Voice", title: "Voice on" });
    sound.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9v6h4l5 4V5L8 9H4z" fill="currentColor"/><path class="dr-ask__waves" d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/><path class="dr-ask__slash" d="M16 9l6 6M22 9l-6 6"/></svg>';
    const head = el("div", { class: "dr-ask__head" }, poseBox,
      el("div", {}, el("strong", { text: "Ranger Zero" }), el("span", { text: "Answers from these docs" })), sound, close);
    const log = el("div", { class: "dr-ask__log", role: "log", "aria-live": "polite" });
    const input = el("input", {
      type: "text", id: "dr-ask-input", autocomplete: "off", maxlength: "200",
      placeholder: "Ask about DataRanger", "aria-label": "Your question",
    });
    const form = el("form", { class: "dr-ask__form" }, input, el("button", { type: "submit", text: "Ask" }));
    const note = el("p", { class: "dr-ask__note", text: "Searches this site in your browser. Nothing you type is sent anywhere." });
    const panel = el("div", { class: "dr-ask__panel", id: "dr-ask-panel", role: "dialog", "aria-label": "Ask Ranger Zero", hidden: "" },
      head, log, form, note);
    const root = el("div", { class: "dr-ask", id: "dr-ask" }, panel, launcher, tuck);
    document.body.append(root);

    const setPose = (name) => {
      pose.dataset.pose = name;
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
      if (window.speechSynthesis) window.speechSynthesis.cancel();
      root.classList.remove("dr-ask--speaking");
      state.open = false;
      panel.hidden = true;
      root.classList.remove("dr-ask--open");
      launcher.setAttribute("aria-expanded", "false");
      save(state);
    };

    /* His voice. He says the page's line aloud when someone clicks him, and
     * only then: browsers do not allow sound before a click, and a page that
     * talks unasked is unwelcome. It uses the voices built into the device
     * (never a voice that is synthesized on a server), so the words are not
     * sent anywhere. The speaker button in the header turns it off, and the
     * choice is remembered on the device. */
    const MUTE = "dr-ask-muted";
    const synth = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window ? window.speechSynthesis : null;
    let muted = false;
    try { muted = localStorage.getItem(MUTE) === "1"; } catch (e) { /* storage is optional */ }
    const page = location.pathname.startsWith(BASE.pathname) ? location.pathname.slice(BASE.pathname.length).replace(/index\.html$/, "") : null;
    const line = () => GREETINGS[page] || GREETING_DEFAULT;
    const voice = () => {
      const local = synth.getVoices().filter((v) => v.localService && /^en(-|_|$)/i.test(v.lang));
      return local.find((v) => v.default) || local.find((v) => /^en[-_]US/i.test(v.lang)) || local[0] || null;
    };
    const quiet = () => { if (synth) synth.cancel(); root.classList.remove("dr-ask--speaking"); };
    const say = (text) => {
      if (!synth || muted) return;
      const v = voice();
      if (!v) return;
      quiet();
      const u = new SpeechSynthesisUtterance(text);
      u.voice = v;
      u.lang = v.lang;
      u.pitch = 1.35;
      u.rate = 1.05;
      u.onstart = () => root.classList.add("dr-ask--speaking");
      u.onend = u.onerror = () => root.classList.remove("dr-ask--speaking");
      synth.speak(u);
    };
    const showSound = () => {
      sound.setAttribute("aria-pressed", String(!muted));
      sound.title = muted ? "Voice off" : "Voice on";
      sound.classList.toggle("dr-ask__sound--off", muted);
    };
    if (!synth) sound.hidden = true;
    else { synth.getVoices(); showSound(); }
    sound.addEventListener("click", () => {
      muted = !muted;
      try { if (muted) localStorage.setItem(MUTE, "1"); else localStorage.removeItem(MUTE); } catch (e) { /* storage is optional */ }
      showSound();
      if (muted) quiet(); else say(line());
    });
    window.addEventListener("pagehide", quiet);

    launcher.addEventListener("click", () => {
      if (root.classList.contains("dr-ask--tucked")) { setTucked(false); return; }
      if (state.open) shut(); else { open(true); say(line()); }
    });
    close.addEventListener("click", () => { shut(); launcher.focus(); });
    form.addEventListener("submit", (e) => { e.preventDefault(); ask(input.value); });
    root.addEventListener("keydown", (e) => { if (e.key === "Escape" && state.open) { shut(); launcher.focus(); } });

    /* Look toward the pointer: the face, eyes, hat and badge each shift by
     * a different amount, which reads as the head turning. Skipped for touch
     * screens and for people who asked for less motion. */
    const fine = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    if (fine && !reduced) {
      let frame = 0;
      let last = null;
      const look = () => {
        frame = 0;
        const box = (state.open ? pose : stage).getBoundingClientRect();
        if (!box.width) return;
        const clamp = (v) => Math.max(-1, Math.min(1, v));
        const dx = clamp((last.clientX - (box.left + box.width / 2)) / (window.innerWidth * 0.45));
        const dy = clamp((last.clientY - (box.top + box.height / 2)) / (window.innerHeight * 0.45));
        root.style.setProperty("--dr-px", dx.toFixed(3));
        root.style.setProperty("--dr-py", dy.toFixed(3));
      };
      window.addEventListener("pointermove", (e) => {
        last = e;
        if (!frame) frame = requestAnimationFrame(look);
      }, { passive: true });
      document.documentElement.addEventListener("pointerleave", () => {
        root.style.setProperty("--dr-px", "0");
        root.style.setProperty("--dr-py", "0");
      });
    }

    /* The small x tucks him down so only his hat shows; a click brings him
     * back. This is remembered on this device. */
    const TUCK = "dr-ask-tucked";
    const tucked = () => { try { return localStorage.getItem(TUCK) === "1"; } catch (e) { return false; } };
    const setTucked = (on) => {
      root.classList.toggle("dr-ask--tucked", on);
      launcher.setAttribute("aria-label", on ? "Bring back Ranger Zero" : "Ask Ranger Zero about the docs");
      try { if (on) localStorage.setItem(TUCK, "1"); else localStorage.removeItem(TUCK); } catch (e) { /* storage is optional */ }
    };
    tuck.addEventListener("click", () => { setTucked(true); launcher.focus(); });
    if (tucked()) setTucked(true);

    /* The landing line: said once per page per visit, a moment after the
     * page settles, and withdrawn after a few seconds or at the first scroll
     * or key press. Not said when the chat is open or he is tucked away.
     * People who asked for less motion still get the line, since it is text;
     * the stylesheet keeps him still while he says it. */
    const greet = () => {
      if (state.open || root.classList.contains("dr-ask--tucked")) return;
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
        if (state.open || root.classList.contains("dr-ask--tucked")) return;
        state.greeted.push(page);
        save(state);
        hint.textContent = line();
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
