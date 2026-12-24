/* Kiertokapula card, bundled with the Kiertokapula integration. */
const DOMAIN = "kiertokapula";
const CARD = "kiertokapula-card";
const VIEWS = ["overview", "list", "calendar", "compact"];
// Without the option the format comes from the user's Home Assistant profile.
const DATE_FORMATS = ["D.M.YYYY", "DD.MM.YYYY", "DD/MM/YYYY", "YYYY-MM-DD"];
const DAY_MS = 86400000;

const WASTE = {
  mixed: ["mdi:trash-can", "#5f6b76"],
  bio: ["mdi:food-apple", "#4c8c2b"],
  cardboard: ["mdi:package-variant", "#a8703a"],
  plastic: ["mdi:bottle-soda-classic", "#8e4fa8"],
  glass: ["mdi:glass-fragile", "#00897b"],
  metal: ["mdi:screw-machine-flat-top", "#546e9c"],
  paper: ["mdi:newspaper-variant", "#1e78c8"],
  energy: ["mdi:fire", "#d9601a"],
  garden: ["mdi:leaf", "#2e7d5b"],
  sludge: ["mdi:water-pump", "#7a6a4f"],
  multi: ["mdi:view-grid", "#c2417c"],
  other: ["mdi:trash-can-outline", "#6b7280"],
};
const waste = (type) => WASTE[type] || WASTE.other;

const TEXTS = {
  fi: {
    title: "Jätehuolto", next: "Seuraava tyhjennys", today: "Tänään", tomorrow: "Huomenna", inDays: (n) => `${n} päivän päästä`, ago: (n) => (n === 0 ? "tänään" : n === 1 ? "eilen" : `${n} päivää sitten`),
    unknown: "Tyhjennyspäiviä ei ole tiedossa", unavailable: "Tietoja ei saatavilla", missing: "Lisää ensin Kiertokapula-integraatio tai valitse sensori.",
    noDate: "Ei tiedossa", last: "Edellinen", missed: "Tyhjennys jäi väliin", moved: "Siirtynyt", movedFrom: (date) => `Siirtynyt päivästä ${date}`, movedShort: (date) => `Aiemmin ${date}`, movedTo: (date) => `Siirtynyt päivään ${date}`, paused: "Keskeytetty", pausedUntil: (date) => `Keskeytetty ${date} asti`,
    everyWeeks: (n) => (n === 1 ? "Joka viikko" : `${n} viikon välein`), perWeek: (n) => `${n} kertaa viikossa`,
    previousMonth: "Edellinen kuukausi", nextMonth: "Seuraava kuukausi",
    form: { entity: "Seuraavan tyhjennyksen sensori", title: "Otsikko", view: "Näkymä", max_items: "Listan rivien enimmäismäärä", date_format: "Päivämäärän muoto", show_interval: "Näytä tyhjennysväli", show_previous: "Näytä edellinen tyhjennyspäivä", show_price: "Näytä tyhjennyksen hinta" },
    helper: { entity: "Tyhjänä kortti löytää sensorin itse. Valitse sensori, jos tililläsi on useita kohteita." },
    views: { overview: "Yleiskuva", list: "Lista", calendar: "Kalenteri", compact: "Tiivis" }, profileFormat: "Home Assistant -profiilin mukaan",
  },
  en: {
    title: "Waste collection", next: "Next emptying", today: "Today", tomorrow: "Tomorrow", inDays: (n) => `In ${n} days`, ago: (n) => (n === 0 ? "today" : n === 1 ? "yesterday" : `${n} days ago`),
    unknown: "No known emptying days", unavailable: "Data unavailable", missing: "Add the Kiertokapula integration first, or choose a sensor.",
    noDate: "Not known", last: "Previous", missed: "Emptying was missed", moved: "Moved", movedFrom: (date) => `Moved from ${date}`, movedShort: (date) => `Was ${date}`, movedTo: (date) => `Moved to ${date}`, paused: "Paused", pausedUntil: (date) => `Paused until ${date}`,
    everyWeeks: (n) => (n === 1 ? "Every week" : `Every ${n} weeks`), perWeek: (n) => `${n} times a week`,
    previousMonth: "Previous month", nextMonth: "Next month",
    form: { entity: "Next emptying sensor", title: "Title", view: "View", max_items: "Maximum number of rows in the list", date_format: "Date format", show_interval: "Show the emptying interval", show_previous: "Show the previous emptying day", show_price: "Show the price of an emptying" },
    helper: { entity: "Leave empty to find the sensor automatically. Choose one if your account has several places." },
    views: { overview: "Overview", list: "List", calendar: "Calendar", compact: "Compact" }, profileFormat: "From the Home Assistant profile",
  },
};

const language = (hass) => hass?.locale?.language || hass?.language || "fi";
const textsFor = (hass) => TEXTS[language(hass).slice(0, 2)] || TEXTS.en;

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

// Days are handled as UTC midnights, so daylight saving time cannot shift them.
function parseDay(iso) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return match ? Date.UTC(+match[1], +match[2] - 1, +match[3]) : null;
}

const parseDays = (list) => (Array.isArray(list) ? list : []).map(parseDay).filter((day) => day !== null);

// "Today" is the day at home, the same as in the integration's sensors, wherever the browser is.
function todayAtHome(hass) {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: hass.config?.time_zone, year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date());
  const value = (type) => parts.find((part) => part.type === type).value;
  return parseDay(`${value("year")}-${value("month")}-${value("day")}`);
}

function formatFixed(day, format) {
  const [year, month, date] = new Date(day).toISOString().slice(0, 10).split("-");
  const values = { YYYY: year, MM: month, M: +month, DD: date, D: +date };
  return format.replace(/YYYY|MM?|DD?/g, (token) => values[token]);
}

// Date in the format chosen in the card, or else in the user's Home Assistant profile, like the frontend does.
function formatDate(day, locale) {
  if (locale?.card_date_format) return formatFixed(day, locale.card_date_format);
  const format = locale?.date_format || "language";
  const lang = format === "system" ? undefined : locale?.language || "fi";
  const formatter = new Intl.DateTimeFormat(lang, { year: "numeric", month: "numeric", day: "numeric", timeZone: "UTC" });
  if (!["DMY", "MDY", "YMD"].includes(format)) return formatter.format(day);
  const parts = formatter.formatToParts(day);
  const value = (type) => parts.find((part) => part.type === type)?.value;
  const separator = parts.find((part) => part.type === "literal")?.value ?? ".";
  const order = { DMY: ["day", "month", "year"], MDY: ["month", "day", "year"], YMD: ["year", "month", "day"] }[format];
  return order.map(value).join(separator);
}

const capitalize = (text, lang) => text.charAt(0).toLocaleUpperCase(lang) + text.slice(1);

function weekday(day, locale, style) {
  const lang = locale?.language || "fi";
  return capitalize(new Intl.DateTimeFormat(lang, { weekday: style, timeZone: "UTC" }).format(day), lang);
}

// 0 = Sunday, from the user's profile.
function firstWeekday(locale) {
  const days = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"];
  const chosen = days.indexOf(locale?.first_weekday);
  if (chosen >= 0) return chosen;
  try {
    const info = new Intl.Locale(locale?.language || "fi");
    return ((info.getWeekInfo?.() ?? info.weekInfo)?.firstDay ?? 1) % 7;
  } catch {
    return 1;
  }
}

function formatPrice(price, locale) {
  const lang = { comma_decimal: "en-US", decimal_comma: "de", space_comma: "fr", system: undefined }[locale?.number_format];
  const known = ["comma_decimal", "decimal_comma", "space_comma", "system"].includes(locale?.number_format);
  return new Intl.NumberFormat(known ? lang : locale?.language || "fi", { style: "currency", currency: "EUR" }).format(price);
}

class KiertokapulaCard extends HTMLElement {
  setConfig(config) {
    const view = config?.view ?? "overview";
    if (!VIEWS.includes(view)) throw new Error(`view must be one of: ${VIEWS.join(", ")}`);
    const format = config?.date_format ?? "profile";
    if (format !== "profile" && !DATE_FORMATS.includes(format)) throw new Error(`date_format must be one of: profile, ${DATE_FORMATS.join(", ")}`);
    this._config = { ...config, view };
    this._month = 0;
    this._render();
  }

  static getStubConfig() {
    return { view: "overview" };
  }

  static getConfigForm() {
    const t = textsFor(document.querySelector("home-assistant")?.hass);
    return {
      schema: [
        { name: "view", default: "overview", selector: { select: { mode: "dropdown", options: VIEWS.map((value) => ({ value, label: t.views[value] })) } } },
        { name: "entity", selector: { entity: { filter: { integration: DOMAIN, domain: "sensor", device_class: "date" } } } },
        { name: "title", selector: { text: {} } },
        { name: "max_items", selector: { number: { min: 1, max: 50, mode: "box" } } },
        { name: "date_format", default: "profile", selector: { select: { mode: "dropdown", options: [
          { value: "profile", label: t.profileFormat },
          ...DATE_FORMATS.map((value) => ({ value, label: `${formatFixed(Date.UTC(2027, 0, 4), value)} (${value})` })),
        ] } } },
        { name: "show_interval", default: true, selector: { boolean: {} } },
        { name: "show_previous", default: true, selector: { boolean: {} } },
        { name: "show_price", default: false, selector: { boolean: {} } },
      ],
      computeLabel: (schema) => t.form[schema.name],
      computeHelper: (schema) => t.helper[schema.name],
    };
  }

  getCardSize() {
    return { overview: 3 + (this._binCount || 1), list: 5, calendar: 6, compact: 1 }[this._config?.view] ?? 4;
  }

  getGridOptions() {
    return { columns: 6, min_columns: 4 };
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _entityId(hass) {
    if (this._config.entity) {
      if (Array.isArray(hass.states[this._config.entity]?.attributes.bins)) return this._config.entity;
      // Another sensor of the same place was chosen: use its device.
      const device = hass.entities?.[this._config.entity]?.device_id;
      const found = device && this._sensors(hass).find((id) => hass.entities[id].device_id === device);
      return found || this._config.entity;
    }
    return this._sensors(hass)[0];
  }

  _sensors(hass) {
    return Object.values(hass.entities || {})
      .filter((e) => e.platform === DOMAIN && e.entity_id.startsWith("sensor.") && Array.isArray(hass.states[e.entity_id]?.attributes.bins))
      .map((e) => e.entity_id)
      .sort();
  }

  _relative(day, today, t) {
    const days = Math.round((day - today) / DAY_MS);
    return days === 0 ? t.today : days === 1 ? t.tomorrow : t.inDays(days);
  }

  // Every coming emptying, one row for a day and a bin.
  _coming(bins) {
    return bins.flatMap((bin) => bin.days.map((day) => ({ day, bin }))).sort((a, b) => a.day - b.day || a.bin.name.localeCompare(b.bin.name));
  }

  _icon(bin, extra = "") {
    const [icon, color] = waste(bin.waste_type);
    return `<div class="badge ${extra}" style="--waste:${color}"><ha-icon icon="${icon}"></ha-icon></div>`;
  }

  // A day inside a sentence, so the weekday is not capitalized.
  _shortDay(day, hass) {
    const name = new Intl.DateTimeFormat(hass.locale?.language || "fi", { weekday: "short", timeZone: "UTC" }).format(day);
    return `${name} ${formatDate(day, hass.locale)}`;
  }

  // Tells that an emptying is not on its original day.
  _notice(text) {
    return `<div class="moved"><ha-icon icon="mdi:calendar-arrow-right"></ha-icon><span>${escapeHtml(text)}</span></div>`;
  }

  // The original days of the emptyings of one day, usually only one.
  _movedFrom(bins, day, hass, text) {
    const days = [...new Set(bins.flatMap((bin) => bin.moved.filter((move) => move.to === day).map((move) => move.from)))].sort((a, b) => a - b);
    return days.length ? this._notice(text(days.map((from) => this._shortDay(from, hass)).join(", "))) : "";
  }

  _hero(coming, today, hass, t) {
    const { day } = coming[0];
    const bins = coming.filter((item) => item.day === day).map((item) => item.bin);
    const days = Math.round((day - today) / DAY_MS);
    const relative = this._relative(day, today, t);
    const name = weekday(day, hass.locale, "long");
    const date = formatDate(day, hass.locale);
    const main = days < 2 ? relative : name;
    const detail = days < 2 ? `${name} ${date}` : `${date} · ${relative}`;
    return `<div class="hero" role="button" tabindex="0">
      ${this._icon(bins[0], `big${days < 2 ? " now" : ""}`)}
      <div class="grow"><div class="label">${escapeHtml(t.next)}</div><div class="main">${escapeHtml(main)}</div>
      <div class="label">${escapeHtml(detail)}</div><div class="names">${escapeHtml(bins.map((bin) => bin.name).join(", "))}</div></div>
    </div>`;
  }

  _binRow(bin, today, hass, t, single) {
    const lines = [];
    if (this._config.show_interval !== false && bin.interval_weeks) {
      lines.push(bin.times_per_week > 1 && bin.interval_weeks === 1 ? t.perWeek(bin.times_per_week) : t.everyWeeks(bin.interval_weeks));
    }
    if (this._config.show_price === true && bin.price) lines.push(formatPrice(bin.price, hass.locale));
    const last = parseDay(bin.previous_date);
    if (this._config.show_previous !== false && last !== null) lines.push(`${t.last} ${t.ago(Math.round((today - last) / DAY_MS))}`);
    // A missed emptying matters until the bin has been emptied after it.
    const missed = parseDays(bin.missed_dates).filter((day) => day <= today && today - day <= 14 * DAY_MS && (last === null || day > last)).pop();
    const pausedTo = parseDay(bin.paused_to);
    const warning = bin.paused
      ? pausedTo === null ? t.paused : t.pausedUntil(formatDate(pausedTo, hass.locale))
      : missed !== undefined ? `${t.missed} ${formatDate(missed, hass.locale)}` : "";
    const warningHtml = warning ? `<div class="warning"><ha-icon icon="${bin.paused ? "mdi:pause-circle" : "mdi:alert"}"></ha-icon><span>${escapeHtml(warning)}</span></div>` : "";
    const day = bin.days[0];
    if (day !== undefined && !single) lines.unshift(`${weekday(day, hass.locale, "short")} ${formatDate(day, hass.locale)}`);
    const move = bin.moved[0];
    const movedHtml = !move ? "" : move.to === day
      ? this._movedFrom([bin], day, hass, t.movedFrom)
      : this._notice(`${t.moved}: ${this._shortDay(move.from, hass)} → ${this._shortDay(move.to, hass)}`);
    // The dot stays with the part before it, so that no line begins with a dot.
    const details = lines.length ? `<div class="label">${lines.map((line, i) => `<span class="part">${escapeHtml(line)}${i < lines.length - 1 ? " ·" : ""}</span>`).join(" ")}</div>` : "";
    // The top of the card already tells the name and the date of an only bin.
    if (single) return details || movedHtml || warningHtml ? `<div class="only">${details}${movedHtml}${warningHtml}</div>` : "";
    const amount = bin.amount > 1 ? `\u00a0×\u00a0${bin.amount}` : "";
    return `<div class="row bin">${this._icon(bin)}
      <div class="grow"><div class="top"><span class="name">${escapeHtml(bin.name + amount)}</span><span class="name">${escapeHtml(day === undefined ? t.noDate : this._relative(day, today, t))}</span></div>
      ${details}${movedHtml}${warningHtml}</div></div>`;
  }

  _list(coming, today, hass, t) {
    const max = Number(this._config.max_items) || 10;
    return coming.slice(0, max).map(({ day, bin }) => `<div class="row${day - today <= DAY_MS ? " soon" : ""}">${this._icon(bin)}
      <div class="grow"><div class="name">${escapeHtml(bin.name)}</div><div class="label">${escapeHtml(`${weekday(day, hass.locale, "long")} ${formatDate(day, hass.locale)}`)}</div>${this._movedFrom([bin], day, hass, t.movedShort)}</div>
      <div class="when name">${escapeHtml(this._relative(day, today, t))}</div></div>`).join("");
  }

  _calendar(bins, today, hass, t) {
    const now = new Date(today);
    const first = Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + this._month, 1);
    const month = new Date(first).getUTCMonth();
    const lang = language(hass);
    const heading = capitalize(new Intl.DateTimeFormat(lang, { month: "long", year: "numeric", timeZone: "UTC" }).format(first), lang);
    const start = first - ((new Date(first).getUTCDay() - firstWeekday(hass.locale) + 7) % 7) * DAY_MS;
    const end = Date.UTC(new Date(first).getUTCFullYear(), month + 1, 1);
    const weeks = Math.ceil((end - start) / DAY_MS / 7);
    let cells = "";
    for (let i = 0; i < 7; i += 1) cells += `<div class="wd" aria-hidden="true">${escapeHtml(weekday(start + i * DAY_MS, hass.locale, "short"))}</div>`;
    for (let i = 0; i < weeks * 7; i += 1) {
      const day = start + i * DAY_MS;
      const past = bins.filter((bin) => bin.past.includes(day));
      const coming = bins.filter((bin) => bin.days.includes(day) && !past.includes(bin));
      const all = [...coming, ...past];
      const movedHere = coming.flatMap((bin) => bin.moved.filter((move) => move.to === day).map((move) => `${bin.name}: ${t.movedFrom(this._shortDay(move.from, hass))}`));
      const movedAway = bins.flatMap((bin) => bin.moved.filter((move) => move.from === day).map((move) => `${bin.name}: ${t.movedTo(this._shortDay(move.to, hass))}`));
      const names = [...all.map((bin) => bin.name), ...movedHere, ...movedAway];
      const label = [`${weekday(day, hass.locale, "long")} ${formatDate(day, hass.locale)}`, ...names].join("\n");
      const classes = ["day", day === today && "today", new Date(day).getUTCMonth() !== month && "dim", all.length && "has", !coming.length && past.length && "past", movedHere.length && "arrived", movedAway.length && !all.length && "left"].filter(Boolean).join(" ");
      const icons = all.slice(0, 3).map((bin) => `<ha-icon icon="${waste(bin.waste_type)[0]}" style="--waste:${waste(bin.waste_type)[1]}"></ha-icon>`).join("");
      cells += `<div class="${classes}" role="img" title="${escapeHtml(label)}" aria-label="${escapeHtml(label.replace(/\n/g, ": "))}"><span>${new Date(day).getUTCDate()}</span><div class="icons">${icons}</div></div>`;
    }
    // A phone has no tooltips, so the moves of the month are also told in words.
    const inMonth = (day) => day >= first && day < end;
    const moves = bins.flatMap((bin) => bin.moved.filter((move) => inMonth(move.from) || inMonth(move.to)).map((move) => ({ ...move, bin })))
      .sort((a, b) => a.to - b.to)
      .map((move) => this._notice(`${move.bin.name}: ${this._shortDay(move.from, hass)} → ${this._shortDay(move.to, hass)}`)).join("");
    const legend = bins.filter((bin, i) => bins.findIndex((b) => b.name === bin.name) === i)
      .map((bin) => `<span><ha-icon icon="${waste(bin.waste_type)[0]}" style="--waste:${waste(bin.waste_type)[1]}"></ha-icon>${escapeHtml(bin.name)}</span>`).join("");
    return `<div class="month"><button class="previous" title="${escapeHtml(t.previousMonth)}" aria-label="${escapeHtml(t.previousMonth)}"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
      <div class="name" aria-live="polite">${escapeHtml(heading)}</div>
      <button class="following" title="${escapeHtml(t.nextMonth)}" aria-label="${escapeHtml(t.nextMonth)}"><ha-icon icon="mdi:chevron-right"></ha-icon></button></div>
      <div class="grid">${cells}</div><div class="legend">${legend}</div>${moves}`;
  }

  _compact(coming, today, hass, t) {
    const { day } = coming[0];
    const bins = coming.filter((item) => item.day === day).map((item) => item.bin);
    return `<div class="row hero" role="button" tabindex="0">${this._icon(bins[0], day - today <= DAY_MS ? "now" : "")}
      <div class="grow"><div class="name">${escapeHtml(bins.map((bin) => bin.name).join(", "))}</div>
      <div class="label">${escapeHtml(`${weekday(day, hass.locale, "long")} ${formatDate(day, hass.locale)}`)}</div>${this._movedFrom(bins, day, hass, t.movedShort)}</div>
      <div class="when name">${escapeHtml(this._relative(day, today, t))}</div></div>`;
  }

  _body(state, today, hass, t) {
    if (!state) return `<div class="empty">${escapeHtml(t.missing)}</div>`;
    if (state.state === "unavailable") return `<div class="empty">${escapeHtml(t.unavailable)}</div>`;
    const bins = (state.attributes.bins || []).map((bin) => ({
      ...bin, name: String(bin.name ?? "").replace(/(\d) l\b/g, "$1\u00a0l"), days: parseDays(bin.dates).filter((day) => day >= today), past: parseDays(bin.past_dates),
      moved: (Array.isArray(bin.moved_dates) ? bin.moved_dates : []).map((move) => ({ from: parseDay(move.from), to: parseDay(move.to) }))
        .filter((move) => move.from !== null && move.to >= today),
    }));
    this._binCount = bins.length;
    const coming = this._coming(bins);
    const { view } = this._config;
    const empty = `<div class="empty">${escapeHtml(t.unknown)}</div>`;
    if (view === "calendar") return bins.length ? this._calendar(bins, today, hass, t) : empty;
    if (view === "overview") {
      const rows = [...bins].sort((a, b) => (a.days[0] ?? Infinity) - (b.days[0] ?? Infinity) || a.name.localeCompare(b.name));
      return (coming.length ? this._hero(coming, today, hass, t) : empty) + rows.map((bin) => this._binRow(bin, today, hass, t, rows.length === 1 && coming.length > 0)).join("");
    }
    if (!coming.length) return empty;
    return view === "list" ? this._list(coming, today, hass, t) : this._compact(coming, today, hass, t);
  }

  _render() {
    let hass = this._hass;
    if (!this._config || !hass) return;
    const format = this._config.date_format;
    if (format && format !== "profile") hass = { ...hass, locale: { ...hass.locale, card_date_format: format } };
    const t = textsFor(hass);
    const id = this._entityId(hass);
    const state = id && hass.states[id];
    const today = todayAtHome(hass);
    const key = JSON.stringify([this._config, this._month, id, state?.state, state?.attributes?.bins, hass.locale, today]);
    if (key === this._lastKey) return;
    this._lastKey = key;

    const compact = this._config.view === "compact";
    const title = this._config.title ?? (compact ? "" : t.title);
    const body = this._body(state, today, hass, t);
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const root = this.shadowRoot;
    const focus = ["hero", "previous", "following"].find((name) => root.activeElement?.classList.contains(name));
    root.innerHTML = `
      <style>
        :host { display: block; height: 100%; }
        ha-card { padding: 16px; box-sizing: border-box; height: 100%; }
        ha-card.compact { padding: 6px 16px; display: flex; flex-direction: column; justify-content: center; }
        h2 { margin: 0 0 12px; font-size: 1.3em; font-weight: 500; line-height: 1.3; }
        .label, .empty { color: var(--secondary-text-color); }
        .label { font-size: 0.9em; }
        .name { font-weight: 500; overflow-wrap: anywhere; }
        .part { white-space: nowrap; }
        .top { display: flex; flex-wrap: wrap; justify-content: space-between; column-gap: 8px; }
        .bin { padding: 6px 0; }
        .bin .badge { width: 32px; height: 32px; --mdc-icon-size: 18px; }
        .only { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--divider-color); }
        .names { font-weight: 500; margin-top: 2px; overflow-wrap: anywhere; }
        .grow { flex: 1; min-width: 0; }
        .hero { display: flex; align-items: center; gap: 14px; cursor: pointer; border-radius: 8px; }
        .hero:focus-visible, button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
        .main { font-size: 1.5em; font-weight: 500; line-height: 1.25; }
        .badge { display: grid; place-items: center; flex: none; width: 40px; height: 40px; border-radius: 50%; color: #fff; background: var(--waste); }
        .badge.big { width: 56px; height: 56px; --mdc-icon-size: 30px; }
        .badge.now { box-shadow: 0 0 0 3px var(--card-background-color, #fff), 0 0 0 5px var(--waste); }
        .row { display: flex; align-items: center; gap: 12px; padding: 8px 0; min-height: 40px; }
        .hero + .row { margin-top: 12px; }
        .row + .row, .hero + .row { border-top: 1px solid var(--divider-color); }
        .row.soon .name { font-weight: 700; }
        .when { flex: none; text-align: right; max-width: 45%; }
        .warning { display: flex; align-items: center; gap: 4px; color: var(--error-color, #db4437); font-size: 0.9em; --mdc-icon-size: 16px; }
        .moved { display: flex; align-items: center; gap: 4px; font-size: 0.9em; font-weight: 500; --mdc-icon-size: 16px; }
        .moved ha-icon { flex: none; color: var(--warning-color, #ffa600); }
        .legend + .moved { margin-top: 8px; }
        .month { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
        button { display: grid; place-items: center; width: 40px; height: 40px; border: 0; border-radius: 50%; background: none; color: var(--primary-text-color); cursor: pointer; }
        .grid { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; text-align: center; }
        .wd { color: var(--secondary-text-color); font-size: 0.8em; }
        .day { box-sizing: border-box; min-height: 46px; padding-top: 3px; border: 2px solid transparent; border-radius: 8px; font-size: 0.95em; line-height: 1.2; }
        .day.has { background: var(--secondary-background-color); font-weight: 700; }
        .day.today { border-color: var(--primary-color); }
        .day.arrived { background: color-mix(in srgb, var(--warning-color, #ffa600) 25%, transparent); }
        .day.left span { text-decoration: line-through; color: var(--secondary-text-color); }
        .day.dim { opacity: 0.35; }
        .day.past .icons { opacity: 0.5; }
        .icons { display: flex; justify-content: center; --mdc-icon-size: 18px; }
        .icons ha-icon, .legend ha-icon { color: var(--waste); }
        .icons ha-icon + ha-icon { margin-left: -3px; }
        .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 12px; color: var(--secondary-text-color); font-size: 0.9em; --mdc-icon-size: 18px; }
        .legend span { display: inline-flex; align-items: center; gap: 4px; }
      </style>
      <ha-card class="${compact ? "compact" : ""}">${title ? `<h2>${escapeHtml(title)}</h2>` : ""}${body}</ha-card>`;
    if (focus) root.querySelector(`.${focus}`)?.focus();
    const move = (step) => () => { this._month += step; this._render(); };
    root.querySelector(".previous")?.addEventListener("click", move(-1));
    root.querySelector(".following")?.addEventListener("click", move(1));
    const hero = root.querySelector(".hero");
    const moreInfo = () => this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: id } }));
    hero?.addEventListener("click", moreInfo);
    hero?.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      moreInfo();
    });
  }
}

const registerCard = () => {
  if (customElements.get(CARD)) return;
  customElements.define(CARD, KiertokapulaCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: "Kiertokapula",
    description: "Jäteastioiden tyhjennyspäivät / Waste bin emptying days",
    preview: true,
    documentationURL: "https://github.com/PilcQ/ha-kiertokapula",
    getEntitySuggestion: (hass, entityId) => {
      if (hass.entities?.[entityId]?.platform !== DOMAIN || !Array.isArray(hass.states[entityId]?.attributes.bins) || !entityId.startsWith("sensor.")) return null;
      const t = textsFor(hass);
      return VIEWS.map((view) => ({ label: t.views[view], config: { type: `custom:${CARD}`, entity: entityId, view } }));
    },
  });
};

// Home Assistant swaps window.customElements for its own registry while it starts, and a
// card defined before that is lost ("Custom element doesn't exist"). So wait for the app.
if (document.querySelector("home-assistant") && !customElements.get("home-assistant")) {
  customElements.whenDefined("home-assistant").then(registerCard);
} else {
  registerCard();
}
