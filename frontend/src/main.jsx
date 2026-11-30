import React, {
  useState,
  useEffect,
  useCallback,
  useRef,
  createContext,
  useContext,
} from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  Send,
  Upload,
  Users,
  MessageSquare,
  Settings,
  FlaskConical,
  LogOut,
  ChevronRight,
  Download,
  RefreshCw,
  Check,
  AlertTriangle,
  Search,
  Play,
  Pause,
  ShieldCheck,
  ArrowUpRight,
  X,
  BriefcaseBusiness,
  Languages,
  FileSpreadsheet,
  House,
  Wallet,
  Heart,
  HeartHandshake,
  Landmark,
} from "lucide-react";
import "./styles.css";

let csrf = "";
async function api(path, { method = "GET", body, ...options } = {}) {
  const headers = {};
  if (method !== "GET") headers["X-CSRF-Token"] = csrf;
  if (body && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const response = await fetch("/api" + path, {
    method,
    credentials: "same-origin",
    headers,
    body:
      body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
    ...options,
  });
  const value = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && path !== "/auth/login")
      window.dispatchEvent(new Event("session-expired"));
    const detail =
      typeof value.detail === "string"
        ? value.detail
        : Array.isArray(value.detail)
          ? value.detail.map((x) => x.msg).join("; ")
          : "Request failed. Please try again.";
    throw new Error(detail);
  }
  return value;
}
const AppContext = createContext(null);
function useAction() {
  const [busy, setBusy] = useState(false);
  const { notify } = useContext(AppContext);
  async function perform(fn, success = "") {
    if (busy) return;
    setBusy(true);
    try {
      const result = await fn();
      if (success) notify(success);
      return result;
    } catch (error) {
      notify(error.message, true);
    } finally {
      setBusy(false);
    }
  }
  return { busy, perform };
}
function useData(path, interval = 5000) {
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [tick, setTick] = useState(0);
  const refresh = useCallback(() => setTick((n) => n + 1), []);
  useEffect(() => {
    if (!path) return;
    let active = true,
      inFlight = false;
    const controller = new AbortController();
    async function load() {
      if (inFlight) return;
      inFlight = true;
      try {
        const result = await api(path, { signal: controller.signal });
        if (active) {
          setData(result);
          setError("");
        }
      } catch (error) {
        if (active && error.name !== "AbortError") setError(error.message);
      } finally {
        inFlight = false;
      }
    }
    load();
    const timer = interval ? setInterval(load, interval) : null;
    return () => {
      active = false;
      controller.abort();
      if (timer) clearInterval(timer);
    };
  }, [path, tick, interval]);
  return { data, error, refresh };
}
const pretty = (value) => (value || "").replaceAll("_", " ");
const date = (value) =>
  value
    ? new Date(value.endsWith("Z") ? value : value + "Z").toLocaleString(
        "en-IN",
        { dateStyle: "medium", timeStyle: "short" },
      )
    : "—";
function Badge({ children, tone = "" }) {
  return <span className={"badge " + tone}>{children}</span>;
}
function Empty({ title, children, icon: Icon = FileSpreadsheet }) {
  return (
    <div className="empty">
      <Icon size={32} />
      <h3>{title}</h3>
      <p>{children}</p>
    </div>
  );
}
function Field({ label, children, hint }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  );
}
function ErrorLine({ error }) {
  return error ? (
    <div className="callout danger">
      <AlertTriangle size={18} />
      {error}
    </div>
  ) : null;
}
function PageHead({ eyebrow = "WORKSPACE", title, children, action }) {
  return (
    <div className="page-head">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{children}</p>
      </div>
      {action}
    </div>
  );
}
function ButtonsPreview({ options = [] }) {
  return (
    <div className="template-buttons">
      {options.map((o, i) => (
        <span key={i}>{o.label}</span>
      ))}
    </div>
  );
}
function TemplatePreview({ campaign, language }) {
  if (!campaign) return null;
  const previewLanguage = campaign.languages[language]
    ? language
    : Object.keys(campaign.languages)[0];
  const content = campaign.languages[previewLanguage];
  return (
    <div className="whatsapp-preview">
      <div className="preview-brand">
        <span className="avatar">MF</span>
        <div>
          <strong>Money Friend</strong>
          <small>Business account</small>
        </div>
        <ShieldCheck size={17} />
      </div>
      <div className="message-preview">
        {content.header_format !== "NONE" && (
          <img
            src={"/media/" + campaign.key + "/" + previewLanguage}
            alt={campaign.title + " campaign image"}
          />
        )}
        <p>{content.body}</p>
        <small>{content.footer}</small>
        <ButtonsPreview options={content.options} />
      </div>
    </div>
  );
}
function Login({ onLogin }) {
  const [email, setEmail] = useState("admin@monyfriend.local"),
    [password, setPassword] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api("/auth/login", {
        method: "POST",
        body: { email, password },
      });
      csrf = r.csrf;
      onLogin(r.user);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="login">
      <div className="login-story">
        <img
          className="brand-logo"
          src="/brand/logo.png?v=moneyfriend-20261006"
          alt="Money Friend — Your Financial Companion"
        />
        <div className="eyebrow">YOUR FINANCIAL COMPANION</div>
        <h1>
          A conversation.
          <br />A connection.
          <br />
          <em>A new possibility.</em>
        </h1>
        <p>
          Manage your loan and insurance campaigns, follow every enquiry, and
          bring your team into the conversation.
        </p>
        <span className="login-caption">
          Loan, insurance & partnership campaigns · English & Hindi
        </span>
      </div>
      <div className="login-form">
        <div className="eyebrow">MONEY FRIEND WORKSPACE</div>
        <h2>Welcome back</h2>
        <p>Sign in to your campaign dashboard.</p>
        <form onSubmit={submit}>
          <Field label="Email">
            <input
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </Field>
          <Field label="Password">
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </Field>
          <ErrorLine error={error} />
          <button className="primary" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
            <ArrowUpRight size={18} />
          </button>
        </form>
        <small className="login-help">
          Your local admin credentials are in the project’s .env file.
        </small>
      </div>
    </div>
  );
}
function Overview() {
  const { data, error, refresh } = useData("/overview");
  const { navigate, user } = useContext(AppContext);
  if (!data)
    return (
      <>
        <PageHead title="Your workspace at a glance">
          Campaigns, conversations and the people behind them.
        </PageHead>
        <ErrorLine error={error} />
        <p>Loading workspace…</p>
      </>
    );
  const cards = [
    ["Contacts", data.customers, Users],
    ["Campaigns", data.campaigns, Send],
    ["Leads", data.leads, BriefcaseBusiness],
    [
      "Delivered",
      (data.messages.delivered || 0) + (data.messages.read || 0),
      Check,
    ],
  ];
  return (
    <>
      <PageHead
        eyebrow="CAMPAIGN WORKSPACE"
        title="Good conversations start here."
        action={
          <button className="secondary" onClick={refresh}>
            <RefreshCw size={16} />
            Refresh
          </button>
        }
      >
        A clear view of your campaigns and customer enquiries.
      </PageHead>
      <ErrorLine error={error} />
      {["admin", "manager"].includes(user.role) && <CustomerSearch />}
      <div className="stat-grid">
        {cards
          .filter(([, n]) => n !== null)
          .map(([label, value, Icon]) => (
            <div className="stat" key={label}>
              <div>
                <span>{label}</span>
                <Icon size={19} />
              </div>
              <strong>{Number(value || 0).toLocaleString("en-IN")}</strong>
              <small>
                {label === "Delivered"
                  ? "Confirmed by WhatsApp"
                  : "Across your workspace"}
              </small>
            </div>
          ))}
      </div>
      <div className="overview-grid">
        <section className="panel">
          <div className="section-title">
            <h2>Message activity</h2>
            <Badge>Last 7 days</Badge>
          </div>
          {data.daily.length ? (
            <div className="activity-chart">
              {data.daily.map((d) => (
                <div key={d.date}>
                  <span>{d.messages}</span>
                  <i
                    style={{
                      height: Math.max(
                        4,
                        (130 * d.messages) /
                          Math.max(...data.daily.map((x) => x.messages)),
                      ),
                    }}
                  />
                  <small>{d.date.slice(5)}</small>
                </div>
              ))}
            </div>
          ) : (
            <Empty title="Your first campaign starts the story" icon={Send}>
              Message activity will appear here when you begin testing or
              sending campaigns.
            </Empty>
          )}
          <div className="status-row">
            {Object.entries(data.messages).map(([s, n]) => (
              <Badge key={s}>
                {pretty(s)}: {n}
              </Badge>
            ))}
          </div>
        </section>
        <section className="next-card">
          <span className="gold-icon">
            <Send size={23} />
          </span>
          <h2>Ready to reach out?</h2>
          <p>
            Upload your audience, choose a campaign and review the message
            before you launch.
          </p>
          <button onClick={() => navigate("campaigns")}>
            Create a campaign
            <ArrowUpRight size={18} />
          </button>
          <div className="next-divider" />
          <small>Try every English and Hindi flow in the test lab.</small>
          <button className="text-button" onClick={() => navigate("lab")}>
            Open test lab
            <ChevronRight size={16} />
          </button>
        </section>
      </div>
      <section className="panel">
        <div className="section-title">
          <h2>Sending status</h2>
          <Badge tone={data.sending_enabled ? "green" : "amber"}>
            {data.sending_enabled
              ? "Live sending enabled"
              : "Simulation available"}
          </Badge>
        </div>
        <p className="muted">
          {data.global_pause
            ? "Sending is globally paused."
            : data.sending_enabled
              ? "Live campaigns require approved templates, campaign media and eligible contacts."
              : "Live sending is off. You can test every flow in the simulator."}
        </p>
        <div className="status-row">
          {Object.entries(data.jobs).map(([s, n]) => (
            <Badge key={s}>
              Jobs {pretty(s)}: {n}
            </Badge>
          ))}
        </div>
      </section>
    </>
  );
}
const mappingFields = ["name", "phone", "language"];
const utilityCardIcons = {
  utility_home_loan: House,
  utility_personal_loan: Wallet,
  utility_business_loan: BriefcaseBusiness,
  utility_agent_partnership: Users,
  utility_health_insurance: Heart,
  utility_life_insurance: HeartHandshake,
  utility_insurance_options: ShieldCheck,
  utility_loan_options: Landmark,
};
function UtilityCardVisual({ campaign }) {
  const Icon = utilityCardIcons[campaign.key] || FileSpreadsheet;
  return (
    <span className="campaign-card-visual" role="img" aria-label={campaign.title}>
      <Icon aria-hidden="true" strokeWidth={1.5} />
    </span>
  );
}
function Imports() {
  const list = useData("/imports");
  const { batchId, setBatchId, navigate } = useContext(AppContext);
  const detail = useData(batchId ? "/imports/" + batchId : null, 2000);
  const [sheet, setSheet] = useState(""),
    [columns, setColumns] = useState({});
  const { busy, perform } = useAction();
  useEffect(() => {
    if (detail.data?.id !== batchId) return;
    const d = detail.data;
    const s = d.mapping.worksheet || Object.keys(d.worksheets)[0] || "";
    setSheet(s);
    const headers = d.worksheets[s] || [];
    setColumns(
      (d.mapping.columns &&
        Object.fromEntries(
          mappingFields.map((f) => [f, d.mapping.columns[f] ?? null]),
        )) ||
        Object.fromEntries(
          mappingFields
            .map((f) => [
              f,
              headers.findIndex((h) => h.toLowerCase().trim() === f),
            ])
            .map(([f, i]) => [f, i < 0 ? null : i]),
        ),
    );
  }, [detail.data?.id, detail.data?.status === "awaiting_mapping"]);
  async function upload(file) {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    await perform(async () => {
      const b = await api("/imports", { method: "POST", body: form });
      setBatchId(b.id);
      list.refresh();
    }, "Workbook uploaded. Reading worksheets…");
  }
  function changeSheet(s) {
    setSheet(s);
    const headers = detail.data.worksheets[s] || [];
    setColumns(
      Object.fromEntries(
        mappingFields
          .map((f) => [
            f,
            headers.findIndex((h) => h.toLowerCase().trim() === f),
          ])
          .map(([f, i]) => [f, i < 0 ? null : i]),
      ),
    );
  }
  const d = detail.data?.id === batchId ? detail.data : null;
  return (
    <>
      <PageHead
        title="Import your audience"
        action={
          <a className="secondary" href="/api/import-template.xlsx">
            <Download size={16} />
            Blank Excel template
          </a>
        }
      >
        Upload an Excel workbook, map its columns and validate your contacts.
      </PageHead>
      <ErrorLine error={list.error || detail.error} />
      <div className="import-layout">
        <section className="panel">
          <label className={"upload-area " + (busy ? "disabled" : "")}>
            <Upload size={28} />
            <strong>{busy ? "Uploading…" : "Choose an Excel workbook"}</strong>
            <span>.xlsx · up to 10 MB · 10,000 recipients</span>
            <input
              aria-label="Upload workbook"
              type="file"
              accept=".xlsx"
              disabled={busy}
              onChange={(e) => {
                upload(e.target.files[0]);
                e.target.value = "";
              }}
            />
          </label>
          <div className="section-title">
            <h2>Recent uploads</h2>
          </div>
          {!list.data?.length ? (
            <p className="muted">Your uploaded audiences will appear here.</p>
          ) : (
            <div className="batch-list">
              {list.data.map((b) => (
                <button
                  className={batchId === b.id ? "active" : ""}
                  key={b.id}
                  onClick={() => setBatchId(b.id)}
                >
                  <FileSpreadsheet size={18} />
                  <div>
                    <strong>{b.filename}</strong>
                    <small>{date(b.created_at)}</small>
                  </div>
                  <Badge
                    tone={
                      b.status === "ready"
                        ? "green"
                        : b.status === "failed"
                          ? "red"
                          : ""
                    }
                  >
                    {pretty(b.status)}
                  </Badge>
                </button>
              ))}
            </div>
          )}
        </section>
        <section className="panel">
          {!d ? (
            <Empty title="Prepare your recipient list">
              Select an upload to map its columns and review the validation
              results.
            </Empty>
          ) : (
            <>
              <div className="section-title">
                <h2>{d.filename}</h2>
                <Badge>{pretty(d.status)}</Badge>
              </div>
              {["inspecting", "validating"].includes(d.status) && (
                <p>
                  Processing your workbook… This screen updates automatically.
                </p>
              )}
              <ErrorLine error={d.error} />
              {d.status === "awaiting_mapping" && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    perform(async () => {
                      await api("/imports/" + d.id + "/validate", {
                        method: "POST",
                        body: {
                          worksheet: sheet,
                          columns,
                        },
                      });
                      detail.refresh();
                      list.refresh();
                    }, "Validation started.");
                  }}
                >
                  <Field label="Worksheet">
                    <select
                      value={sheet}
                      onChange={(e) => changeSheet(e.target.value)}
                    >
                      {Object.keys(d.worksheets).map((s) => (
                        <option key={s}>{s}</option>
                      ))}
                    </select>
                  </Field>
                  <div className="form-grid">
                    {mappingFields.map((f) => (
                      <Field
                        key={f}
                        label={pretty(f) + (["name", "phone"].includes(f) ? " *" : "")}
                      >
                        <select
                          value={columns[f] ?? ""}
                          onChange={(e) =>
                            setColumns({
                              ...columns,
                              [f]:
                                e.target.value === ""
                                  ? null
                                  : Number(e.target.value),
                            })
                          }
                        >
                          <option value="">Not mapped</option>
                          {(d.worksheets[sheet] || []).map((h, i) => (
                            <option value={i} key={i}>
                              {h || "Column " + (i + 1)}
                            </option>
                          ))}
                        </select>
                      </Field>
                    ))}
                  </div>
                  <p className="muted">
                    Empty or invalid names and every occurrence of a repeated
                    name in this worksheet will be excluded. Capitalization and
                    extra spaces do not make a name unique. Map the name column
                    to include eligible recipients.
                  </p>
                  <button
                    className="primary"
                    disabled={busy || columns.phone == null}
                  >
                    {busy ? "Starting…" : "Validate audience"}
                    <Check size={16} />
                  </button>
                </form>
              )}
              {d.status === "ready" && (
                <>
                  <div className="summary-grid">
                    {Object.entries(d.summary).map(([k, v]) => (
                      <div key={k}>
                        <strong>{v}</strong>
                        <small>{pretty(k)}</small>
                      </div>
                    ))}
                  </div>
                  <div className="callout">
                    <ShieldCheck size={20} />
                    <span>
                      Validation checks the data. Campaign previews separately
                      check opt-outs, active conversations and template
                      readiness.
                    </span>
                  </div>
                  <button
                    className="primary"
                    onClick={() => navigate("campaigns")}
                  >
                    Choose a campaign
                    <ChevronRight size={17} />
                  </button>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Row</th>
                          <th>Name</th>
                          <th>Phone</th>
                          <th>Language</th>
                          <th>Validation</th>
                        </tr>
                      </thead>
                      <tbody>
                        {d.rows.map((r) => (
                          <tr key={r.row_number}>
                            <td>{r.row_number}</td>
                            <td>{r.name || "—"}</td>
                            <td>{r.phone || "—"}</td>
                            <td>{r.language || "Default"}</td>
                            <td>{r.reason || "Valid contact"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <small>Previewing the first 100 rows.</small>
                </>
              )}
            </>
          )}
        </section>
      </div>
    </>
  );
}
function Campaigns() {
  const catalogue = useData("/catalogue", 15000),
    imports = useData("/imports"),
    history = useData("/campaigns", 3000);
  const { batchId, setBatchId, navigate } = useContext(AppContext);
  const [key, setKey] = useState("utility_home_loan"),
    [language, setLanguage] = useState("en"),
    [mode, setMode] = useState("live"),
    [testCampaign, setTestCampaign] = useState(false),
    [preview, setPreview] = useState(null),
    [excludedLimit, setExcludedLimit] = useState(100),
    [accepted, setAccepted] = useState(false),
    [launchKey, setLaunchKey] = useState("");
  const { busy, perform } = useAction();
  useEffect(() => {
    setPreview(null);
    setAccepted(false);
    setLaunchKey("");
  }, [key, language, mode, batchId, testCampaign]);
  const campaigns = catalogue.data?.campaigns || [],
    selected = campaigns.find((c) => c.key === key),
    ready = imports.data?.filter((b) => b.status === "ready") || [];
  const request = {
    batch_id: batchId,
    campaign_key: key,
    default_language: language,
    mode,
    test_campaign: mode === "live" && testCampaign,
  };
  async function doPreview() {
    await perform(async () => {
      setPreview(
        await api("/campaigns/preview", { method: "POST", body: request }),
      );
      setLaunchKey(crypto.randomUUID());
      setAccepted(false);
      setExcludedLimit(100);
    });
  }
  async function launch() {
    await perform(
      async () => {
        await api("/campaigns", {
          method: "POST",
          body: {
            ...request,
            preview_hash: preview.preview_hash,
            launch_key: launchKey,
            accept_exclusions: accepted,
          },
        });
        setPreview(null);
        history.refresh();
      },
      mode === "simulation"
        ? "Simulation queued. Open the inbox to test customer responses."
        : "Campaign queued for sending.",
    );
  }
  return (
    <>
      <PageHead
        title="A campaign for every need"
        action={
          <button className="secondary" onClick={() => navigate("imports")}>
            <Upload size={16} />
            Import audience
          </button>
        }
      >
        Choose a campaign, review your audience and send the matching approved
        template.
      </PageHead>
      <ErrorLine error={catalogue.error || history.error || imports.error} />
      <div className="campaign-grid">
        {campaigns.map((c) => (
          <button
            key={c.key}
            onClick={() => {
              setKey(c.key);
              if (!c.languages[language]) setLanguage(Object.keys(c.languages)[0]);
            }}
            className={"campaign-card " + (key === c.key ? "selected" : "")}
          >
            {(c.languages[language] || c.languages[Object.keys(c.languages)[0]]).header_format === "NONE" ? (
              <UtilityCardVisual campaign={c} />
            ) : (
              <img
                src={"/media/" + c.key + "/" + (c.languages[language] ? language : Object.keys(c.languages)[0])}
                alt={c.title + " campaign"}
              />
            )}
            <div>
              <strong>{c.title}</strong>
              <small>
                <Languages size={13} />
                {Object.keys(c.languages).map((lang) => lang === "hi" ? "Hindi" : "English").join(" & ")}
              </small>
              {key === c.key && (
                <span className="selected-dot">
                  <Check size={12} />
                </span>
              )}
            </div>
          </button>
        ))}
      </div>
      <div className="campaign-builder">
        <section className="panel">
          <div className="section-title">
            <h2>Prepare {selected?.title || "campaign"}</h2>
            <Badge tone={mode === "live" ? "green" : "amber"}>
              {mode === "live" ? "Live campaign" : "Simulation"}
            </Badge>
          </div>
          <div className="form-grid">
            <Field label="Validated audience">
              <select
                value={batchId || ""}
                onChange={(e) => setBatchId(e.target.value)}
              >
                <option value="">Choose an upload</option>
                {ready.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.filename} · {b.summary.valid} valid
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Default language">
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
              >
                {Object.keys(selected?.languages || { en: {} }).map((lang) => (
                  <option key={lang} value={lang}>{lang === "hi" ? "Hindi" : "English"}</option>
                ))}
              </select>
            </Field>
          </div>
          <Field
            label="Campaign mode"
            hint="The recipient’s language column overrides the default."
          >
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="simulation">
                Simulation — sends no WhatsApp messages
              </option>
              <option value="live">Live — sends WhatsApp messages</option>
            </select>
          </Field>
          {mode === "live" && (
            <label className="check">
              <input
                type="checkbox"
                checked={testCampaign}
                onChange={(e) => setTestCampaign(e.target.checked)}
              />
              Internal test campaign — only designated test numbers; skips the
              campaign cooldown. Close each test conversation before starting
              another.
            </label>
          )}
          <button
            className="primary"
            disabled={busy || !batchId}
            onClick={doPreview}
          >
            {busy ? "Working…" : "Preview audience"}
            <ChevronRight size={16} />
          </button>
          {!ready.length && (
            <p className="muted">
              Upload and validate an audience first, or explore every flow in
              the test lab.
            </p>
          )}
          {preview && (
            <div className="audience-preview">
              <h3>Audience review</h3>
              <div className="summary-grid">
                <div>
                  <strong>{preview.total}</strong>
                  <small>Total rows</small>
                </div>
                <div>
                  <strong>{preview.eligible}</strong>
                  <small>Eligible</small>
                </div>
                <div>
                  <strong>{preview.excluded_count}</strong>
                  <small>Excluded</small>
                </div>
              </div>
              <p className="muted">
                English: {preview.languages.en} · Hindi: {preview.languages.hi}
              </p>
              {preview.excluded_count > 0 && (
                <>
                  <details>
                    <summary>
                      Review excluded rows ({preview.excluded_count})
                    </summary>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Row</th>
                            <th>Name</th>
                            <th>Phone</th>
                            <th>Reason</th>
                          </tr>
                        </thead>
                        <tbody>
                          {preview.excluded.slice(0, excludedLimit).map((r) => (
                            <tr key={r.row_number}>
                              <td>{r.row_number}</td>
                              <td>{r.name || "—"}</td>
                              <td>{r.phone || "—"}</td>
                              <td>{r.reason}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {preview.excluded.length > excludedLimit && (
                      <button
                        className="secondary"
                        onClick={() => setExcludedLimit((limit) => limit + 100)}
                      >
                        Show more excluded rows
                      </button>
                    )}
                    <a
                      href={
                        "/api/reports/exclusions.csv?" +
                        new URLSearchParams(request)
                      }
                    >
                      Download all exclusions
                    </a>
                  </details>
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={accepted}
                      onChange={(e) => setAccepted(e.target.checked)}
                    />
                    I reviewed the exclusions and want to proceed with eligible
                    recipients only.
                  </label>
                </>
              )}
              <div className="callout">
                <ShieldCheck size={18} />
                {mode === "live"
                  ? "Launching sends the reviewed template to eligible recipients."
                  : "Simulation follows the same flow without contacting recipients."}
              </div>
              <button
                className="primary"
                disabled={
                  busy ||
                  !preview.eligible ||
                  (preview.excluded_count > 0 && !accepted)
                }
                onClick={launch}
              >
                <Send size={16} />
                {busy
                  ? "Launching…"
                  : mode === "live"
                    ? testCampaign
                      ? "Launch live test"
                      : "Launch live campaign"
                    : "Launch simulation"}
              </button>
            </div>
          )}
        </section>
        <TemplatePreview campaign={selected} language={language} />
      </div>
      <section className="panel">
        <div className="section-title">
          <h2>Campaign history</h2>
          <button
            className="icon-button"
            title="Refresh history"
            onClick={history.refresh}
          >
            <RefreshCw size={16} />
          </button>
        </div>
        {!history.data?.length ? (
          <Empty title="No campaigns launched yet" icon={Send}>
            Your launches, responses and delivery states will appear here.
          </Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Campaign</th>
                  <th>Mode</th>
                  <th>Status</th>
                  <th>Messages</th>
                  <th>Responses</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {history.data.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <strong>{c.title}</strong>
                      <small>{date(c.created_at)}</small>
                    </td>
                    <td>
                      <Badge tone={c.mode === "live" ? "green" : "amber"}>
                        {c.mode}
                        {c.test_campaign ? " · internal test" : ""}
                      </Badge>
                    </td>
                    <td>
                      {c.state === "paused"
                        ? "Paused"
                        : c.sending_complete
                          ? "Queue completed"
                          : "Processing"}
                    </td>
                    <td>
                      <div className="status-row">
                        {Object.entries(c.counts).map(([s, n]) => (
                          <Badge key={s}>
                            {s}: {n}
                          </Badge>
                        ))}
                      </div>
                    </td>
                    <td>{c.responses}</td>
                    <td>
                      <button
                        className="secondary small-button"
                        disabled={busy}
                        onClick={() =>
                          perform(async () => {
                            await api(
                              "/campaigns/" +
                                c.id +
                                "/" +
                                (c.state === "paused" ? "resume" : "pause"),
                              { method: "POST" },
                            );
                            history.refresh();
                          })
                        }
                      >
                        {c.state === "paused" ? (
                          <Play size={14} />
                        ) : (
                          <Pause size={14} />
                        )}{" "}
                        {c.state === "paused" ? "Resume" : "Pause"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
function TestLab() {
  const catalogue = useData("/catalogue", 15000);
  const [language, setLanguage] = useState("en");
  const [previewConversationId, setPreviewConversationId] = useState("");
  const previewRef = useRef(null);
  useEffect(() => {
    if (previewConversationId) previewRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [previewConversationId]);
  const { busy, perform } = useAction();
  async function start(key) {
    await perform(async () => {
      const r = await api("/test-lab", {
        method: "POST",
        body: { campaign_key: key, language },
      });
      setPreviewConversationId(r.conversation_id);
    });
  }
  return (
    <>
      <PageHead
        eyebrow="FLOW TEST LAB"
        title="Try the whole conversation."
        action={
          <select
            aria-label="Test language"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
          >
            <option value="en">English</option>
            <option value="hi">Hindi</option>
          </select>
        }
      >
        Test all {catalogue.data?.campaigns.length || 0} campaigns in their available
        languages. Each test starts a fresh simulated customer.
      </PageHead>
      <ErrorLine error={catalogue.error} />
      <div className="callout">
        <FlaskConical size={20} />
        Choose a campaign, then use the customer response buttons in the preview below.
        Simulated messages never go to WhatsApp.
      </div>
      <div className="lab-grid">
        {catalogue.data?.campaigns.map((c) => {
          const content = c.languages[language];
          if (!content) return (
            <section className="panel lab-card" key={c.key}>
              <div>
                <h2>{c.title}</h2>
                <Badge>English only</Badge>
                <p>Select English above to test this campaign.</p>
              </div>
            </section>
          );
          const b = catalogue.data.bindings.find(
            (b) => b.campaign_key === c.key && b.language === language,
          );
          return (
            <section className="panel lab-card" key={c.key}>
              {content.header_format !== "NONE" && (
                <img src={"/media/" + c.key + "/" + language} alt={c.title} />
              )}
              <div>
                <h2>{c.title}</h2>
                <Badge
                  tone={
                    b?.status === "APPROVED" && !b.match_error
                      ? "green"
                      : "amber"
                  }
                >
                  {b?.status || "Not synced"} · {language.toUpperCase()}
                </Badge>
                <p>{content.body}</p>
                <ButtonsPreview options={content.options} />
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => start(c.key)}
                >
                  <Play size={15} />
                  Test this flow
                </button>
              </div>
            </section>
          );
        })}
      </div>
      {previewConversationId && (
        <section ref={previewRef}>
          <Inbox previewConversationId={previewConversationId} />
        </section>
      )}
    </>
  );
}
function CustomerSearch() {
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const term = input.trim();
  useEffect(() => {
    const timer = setTimeout(() => setQuery(term), 250);
    return () => clearTimeout(timer);
  }, [term]);
  return (
    <section className="panel customer-search" aria-labelledby="customer-search-title">
      <h2 id="customer-search-title">Find a customer</h2>
      <label className="search">
        <Search size={17} aria-hidden="true" />
        <input
          type="search"
          aria-label="Search customers by name or phone number"
          placeholder="Search by name or phone number"
          maxLength={100}
          value={input}
          onChange={(event) => setInput(event.target.value)}
        />
      </label>
      {term.length < 2 ? (
        <small>Enter at least two characters to search.</small>
      ) : query !== term ? (
        <p role="status">Searching customers…</p>
      ) : (
        <CustomerSearchResults key={query} query={query} />
      )}
    </section>
  );
}

function CustomerSearchResults({ query }) {
  const { data, error } = useData(
    "/customers?limit=25&q=" + encodeURIComponent(query),
    0,
  );
  if (error) return <ErrorLine error={error} />;
  if (!data) return <p role="status">Searching customers…</p>;
  if (!data.length) return <p role="status">No customers match your search.</p>;
  return (
    <>
      <p role="status">
        {data.length === 25
          ? "Showing the first 25 matches. Narrow your search for more specific results."
          : `${data.length} ${data.length === 1 ? "match" : "matches"}`}
      </p>
      <div className="table-wrap">
        <table aria-label="Customer search results">
          <thead>
            <tr>
              <th>Name</th>
              <th>Phone</th>
              <th>Promotion status</th>
              <th>Last customer reply</th>
            </tr>
          </thead>
          <tbody>
            {data.map((customer) => (
              <tr key={customer.id}>
                <td>{customer.name || "Unnamed contact"}</td>
                <td>{customer.phone}</td>
                <td>
                  <Badge tone={customer.suppressed ? "red" : "green"}>
                    {customer.suppressed ? "Opted out" : "Not opted out"}
                  </Badge>
                </td>
                <td>{date(customer.last_inbound_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
const leadStatuses = [
  "New Lead",
  "Interested",
  "Callback Required",
  "Assigned to Executive",
  "Contacted",
  "Converted",
  "Not Interested",
];
function LeadEditor({ lead, users, refresh }) {
  const { user, navigate, setConversationId } = useContext(AppContext);
  const [status, setStatus] = useState(lead.status),
    [assignee, setAssignee] = useState(lead.assigned_to || ""),
    [note, setNote] = useState("");
  const { busy, perform } = useAction();
  useEffect(() => {
    setStatus(lead.status);
    setAssignee(lead.assigned_to || "");
  }, [lead.status, lead.assigned_to]);
  return (
    <div className="lead-editor">
      <div className="form-grid">
        <Field label="Lead status">
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            {leadStatuses.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </Field>
        <Field label="Assigned team member">
          <select
            disabled={user.role === "executive"}
            value={assignee}
            onChange={(e) => setAssignee(e.target.value)}
          >
            <option value="">Unassigned</option>
            {users.map((u) => (
              <option value={u.id} key={u.id}>
                {u.name} · {u.role}
              </option>
            ))}
          </select>
        </Field>
      </div>
      <div className="answers">
        {Object.entries(lead.answers).map(([k, v]) => (
          <span key={k}>
            <small>{pretty(k)}</small>
            <strong>{v}</strong>
          </span>
        ))}
      </div>
      {lead.notes.map((n, i) => (
        <div className="lead-note" key={i}>
          {n.body}
          <small>{date(n.created_at)}</small>
        </div>
      ))}
      <Field label="Add a note">
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={2}
          maxLength={2000}
        />
      </Field>
      <div className="button-row">
        <button
          className="primary"
          disabled={busy}
          onClick={() =>
            perform(async () => {
              await api("/leads/" + lead.id, {
                method: "PATCH",
                body: { status, assigned_to: assignee || null, note },
              });
              setNote("");
              refresh();
            }, "Lead updated.")
          }
        >
          <Check size={15} />
          Save lead
        </button>
        <button
          className="secondary"
          onClick={() => {
            setConversationId(lead.conversation_id);
            navigate("inbox");
          }}
        >
          Open conversation
          <ChevronRight size={15} />
        </button>
      </div>
    </div>
  );
}
function Leads() {
  const leads = useData("/leads"),
    users = useData("/users", 15000);
  const { user } = useContext(AppContext);
  const [filter, setFilter] = useState("all");
  const items =
    leads.data?.filter((l) => filter === "all" || l.mode === filter) || [];
  return (
    <>
      <PageHead
        title="Every enquiry, in view"
        action={
          user.role !== "executive" && (
            <a className="secondary" href="/api/reports/leads.csv">
              <Download size={16} />
              Export leads
            </a>
          )
        }
      >
        Review customer answers, assign an executive and track progress.
      </PageHead>
      <ErrorLine error={leads.error || users.error} />
      <div className="toolbar">
        <select
          aria-label="Lead mode filter"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="all">Live & simulated leads</option>
          <option value="live">Live leads</option>
          <option value="simulation">Simulated leads</option>
        </select>
        <Badge>{items.length} leads</Badge>
      </div>
      {!items.length ? (
        <section className="panel">
          <Empty
            title="Your next conversation could become a lead"
            icon={BriefcaseBusiness}
          >
            Interested customer responses will appear here with the answers they
            share.
          </Empty>
        </section>
      ) : (
        <div className="leads-list">
          {items.map((l) => (
            <details className="panel lead-card" key={l.id}>
              <summary>
                <span className="avatar">
                  {l.customer.name?.slice(0, 1) || "C"}
                </span>
                <div>
                  <strong>{l.customer.name || l.customer.phone}</strong>
                  <small>
                    {l.customer.phone} ·{" "}
                    {pretty(l.product) || "Product enquiry"}
                  </small>
                </div>
                <Badge tone={l.mode === "simulation" ? "amber" : "green"}>
                  {l.mode}
                </Badge>
                <Badge>{l.status}</Badge>
                <ChevronRight size={17} />
              </summary>
              <LeadEditor
                lead={l}
                users={users.data || []}
                refresh={leads.refresh}
              />
            </details>
          ))}
        </div>
      )}
    </>
  );
}
function Inbox({ previewConversationId = "" }) {
  const isLabPreview = !!previewConversationId;
  const [streamOnline, setStreamOnline] = useState(false);
  const list = useData(isLabPreview ? null : "/conversations", streamOnline ? 15000 : 2000);
  const { conversationId: selectedConversationId, setConversationId, user } = useContext(AppContext);
  const conversationId = previewConversationId || selectedConversationId;
  const detail = useData(
    conversationId ? "/conversations/" + conversationId : null,
    isLabPreview ? 1500 : streamOnline ? 15000 : 2000,
  );
  const refreshInbox = useCallback(() => {
    list.refresh();
    detail.refresh();
  }, [list.refresh, detail.refresh]);
  useEffect(() => {
    if (isLabPreview || !("EventSource" in window)) return;
    let pending = null;
    const source = new EventSource("/api/inbox/events");
    const refresh = () => {
      if (pending) return;
      pending = setTimeout(() => {
        pending = null;
        refreshInbox();
      }, 200);
    };
    source.onopen = () => setStreamOnline(true);
    source.onerror = () => setStreamOnline(false);
    source.addEventListener("inbox", refresh);
    source.addEventListener("session-expired", () => {
      source.close();
      setStreamOnline(false);
      window.dispatchEvent(new Event("session-expired"));
    });
    const visible = () => {
      if (document.visibilityState === "visible") refresh();
    };
    document.addEventListener("visibilitychange", visible);
    window.addEventListener("online", refresh);
    return () => {
      source.close();
      if (pending) clearTimeout(pending);
      document.removeEventListener("visibilitychange", visible);
      window.removeEventListener("online", refresh);
    };
  }, [isLabPreview, refreshInbox]);
  const [mode, setMode] = useState("all"),
    [reply, setReply] = useState(""),
    [simText, setSimText] = useState("");
  const { busy, perform } = useAction();
  const selectedIsVisible = isLabPreview
    ? detail.data?.mode === "simulation"
    : list.data?.some((x) => x.id === conversationId && (mode === "all" || x.mode === mode));
  const c = detail.data?.id === conversationId && selectedIsVisible ? detail.data : null;
  useEffect(() => {
    if (!isLabPreview && list.data && conversationId && !selectedIsVisible) {
      setConversationId("");
      setReply("");
      setSimText("");
    }
  }, [isLabPreview, list.data, conversationId, selectedIsVisible, setConversationId]);
  const messageList = useRef(null);
  useEffect(() => {
    if (messageList.current)
      messageList.current.scrollTop = messageList.current.scrollHeight;
  }, [c?.id, c?.messages.length]);
  const items =
    list.data?.filter((c) => mode === "all" || c.mode === mode) || [];
  async function simulate(choice = null) {
    await perform(async () => {
      await api("/conversations/" + c.id + "/simulate", {
        method: "POST",
        body: {
          text: choice ? choice.label : simText,
          choice_id: choice?.id || "",
        },
      });
      setSimText("");
      detail.refresh();
      list.refresh();
    });
  }
  return (
    <>
      <PageHead title={isLabPreview ? "Simulation preview" : "The conversation continues"}
        action={<Badge tone={streamOnline ? "green" : "amber"}>{isLabPreview ? "Simulation" : streamOnline ? "Live updates" : "Automatic refresh"}</Badge>}>
        {isLabPreview ? "Use the buttons below to simulate customer responses. No WhatsApp messages are sent." : "Customer replies and interactions appear here automatically. Unanswered and STOP-only conversations stay hidden."}
      </PageHead>
      <ErrorLine error={list.error || (conversationId ? detail.error : "")} />
      <div className="inbox" style={isLabPreview ? { gridTemplateColumns: "1fr" } : undefined}>
        {!isLabPreview && <aside className="conversation-list">
          <select
            aria-label="Inbox mode filter"
            value={mode}
            onChange={(e) => setMode(e.target.value)}
          >
            <option value="all">All conversations</option>
            <option value="live">Live conversations</option>
            <option value="simulation">Simulations</option>
          </select>
          {!items.length ? (
            <p className="muted">
              No qualifying customer responses yet. Conversations appear here after a non-STOP reply or interaction.
            </p>
          ) : (
            items.map((x) => (
              <button
                className={conversationId === x.id ? "active" : ""}
                key={x.id}
                onClick={() => {
                  setConversationId(x.id);
                  setReply("");
                  setSimText("");
                }}
              >
                <span className="avatar">
                  {x.customer.name?.slice(0, 1) || "C"}
                </span>
                <div>
                  <strong>{x.customer.name || x.customer.phone}</strong>
                  <small>
                    {pretty(x.product) || "Enquiry"} ·{" "}
                    {x.language.toUpperCase()}
                  </small>
                  <span className="conversation-state">
                    {pretty(x.state)} · {x.mode}
                  </span>
                  <small>{date(x.last_customer_activity_at)}</small>
                </div>
                <ChevronRight size={14} />
              </button>
            ))
          )}
        </aside>}
        <section className="chat">
          {!c ? (
            <Empty title="Choose a conversation" icon={MessageSquare}>
              See each message, test responses and manage the handover.
            </Empty>
          ) : (
            <>
              <div className="chat-head">
                <div>
                  <h2>{c.customer.name || c.customer.phone}</h2>
                  <small>
                    {c.customer.phone} · {c.language.toUpperCase()} ·{" "}
                    {pretty(c.node)}
                  </small>
                </div>
                <Badge tone={c.mode === "simulation" ? "amber" : "green"}>
                  {c.mode}
                </Badge>
                <Badge>{pretty(c.state)}</Badge>
                {!["closed", "stopped"].includes(c.state) && (
                  <button
                    className="secondary small-button"
                    disabled={busy}
                    onClick={() =>
                      perform(async () => {
                        await api("/conversations/" + c.id + "/close", {
                          method: "POST",
                        });
                        detail.refresh();
                        list.refresh();
                      }, "Conversation closed.")
                    }
                  >
                    Close
                  </button>
                )}
              </div>
              <div className="messages" ref={messageList}>
                {c.messages.map((m) => (
                  <div className={"bubble " + m.direction} key={m.id}>
                    {m.payload.image && (
                      <img
                        src={m.payload.image}
                        alt="Opening campaign artwork"
                      />
                    )}
                    <p>{m.body}</p>
                    {(m.payload.footer ||
                      m.payload.wire?.interactive?.footer?.text) && (
                      <small className="message-footer">
                        {m.payload.footer ||
                          m.payload.wire?.interactive?.footer?.text}
                      </small>
                    )}
                    {m.payload.options?.length > 0 && (
                      <ButtonsPreview options={m.payload.options} />
                    )}
                    <small className="message-meta">
                      {date(m.created_at)} · {pretty(m.state)}
                      {m.kind === "agent" ? " · Team reply" : ""}
                    </small>
                    {m.error && (
                      <span className="message-error">{m.error}</span>
                    )}
                  </div>
                ))}
              </div>
              {c.mode === "simulation" && user.role !== "executive" && (
                <div className="simulation-control">
                  <div className="eyebrow">
                    <FlaskConical size={14} />
                    CUSTOMER SIMULATOR
                  </div>
                  <div className="choice-buttons">
                    {c.choices.map((choice) => (
                      <button
                        className="secondary"
                        disabled={busy}
                        onClick={() => simulate(choice)}
                        key={choice.id}
                      >
                        {choice.label}
                      </button>
                    ))}
                  </div>
                  <form
                    className="compose"
                    onSubmit={(e) => {
                      e.preventDefault();
                      simulate();
                    }}
                  >
                    <input
                      aria-label="Simulated customer message"
                      placeholder="Type a customer reply, STOP, TEAM, English or Hindi"
                      maxLength={1000}
                      value={simText}
                      onChange={(e) => setSimText(e.target.value)}
                    />
                    <button
                      className="secondary"
                      disabled={busy || !simText.trim()}
                    >
                      Send reply
                      <ChevronRight size={16} />
                    </button>
                  </form>
                </div>
              )}
              {!["closed", "stopped"].includes(c.state) && (
                <form
                  className="team-compose"
                  onSubmit={(e) => {
                    e.preventDefault();
                    perform(async () => {
                      await api("/conversations/" + c.id + "/reply", {
                        method: "POST",
                        body: { body: reply },
                      });
                      setReply("");
                      detail.refresh();
                    }, "Team reply queued.");
                  }}
                >
                  <label htmlFor="team-reply">
                    Reply as the human team{" "}
                    <small>Sending takes over the conversation.</small>
                  </label>
                  <div className="compose">
                    <textarea
                      id="team-reply"
                      placeholder="Write a reply…"
                      value={reply}
                      onChange={(e) => setReply(e.target.value)}
                      maxLength={1024}
                      rows={2}
                    />
                    <button
                      className="primary"
                      disabled={busy || !reply.trim()}
                    >
                      <Send size={15} />
                      Send
                    </button>
                  </div>
                </form>
              )}
            </>
          )}
        </section>
      </div>
    </>
  );
}
function BindingRow({ binding: b, campaign, refresh }) {
  const [name, setName] = useState(b.template_name),
    [language, setLanguage] = useState(b.meta_language);
  const { busy, perform } = useAction();
  const dirty = name !== b.template_name || language !== b.meta_language;
  const needsImage = campaign?.languages[b.language]?.header_format !== "NONE";
  return (
    <tr>
      <td>
        <strong>{campaign?.title || pretty(b.campaign_key)}</strong>
        <small>{b.language === "hi" ? "Hindi" : "English"}</small>
      </td>
      <td>
        <input
          aria-label={b.campaign_key + " " + b.language + " template name"}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <input
          className="language-input"
          aria-label={b.campaign_key + " " + b.language + " Meta language"}
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        />
      </td>
      <td>
        <Badge
          tone={b.status === "APPROVED" && !b.match_error ? "green" : "amber"}
        >
          {b.status}
        </Badge>
        {b.match_error && <small className="error-text">{b.match_error}</small>}
        <small>Checked: {date(b.checked_at)}</small>
      </td>
      <td>
        <Badge tone={!needsImage || b.media_id ? "green" : "amber"}>
          {!needsImage ? "Not required" : b.media_id ? "Uploaded" : "Not uploaded"}
        </Badge>
      </td>
      <td>
        <div className="button-row">
          {dirty && (
            <button
              className="secondary small-button"
              disabled={busy}
              onClick={() =>
                perform(async () => {
                  await api("/bindings/" + b.id, {
                    method: "PUT",
                    body: { template_name: name, meta_language: language },
                  });
                  refresh();
                }, "Binding saved. Sync Meta status again.")
              }
            >
              Save
            </button>
          )}
          <button
            className="secondary small-button"
            disabled={busy || !needsImage}
            onClick={() =>
              perform(async () => {
                await api("/bindings/" + b.id + "/media", { method: "POST" });
                refresh();
              }, "Campaign image uploaded to Meta.")
            }
          >
            <Upload size={13} />
            {busy ? "Working…" : "Upload image"}
          </button>
        </div>
      </td>
    </tr>
  );
}
function Integration() {
  const settings = useData("/settings", 10000),
    catalogue = useData("/catalogue", 10000);
  const [form, setForm] = useState(null),
    [showToken, setShowToken] = useState(false);
  const { busy, perform } = useAction();
  const { notify } = useContext(AppContext);
  useEffect(() => {
    if (settings.data && !form)
      setForm({
        ...settings.data,
        app_secret: "",
        access_token: "",
        test_phones_text: (settings.data.test_recipient_phones || []).join(
          ", ",
        ),
      });
  }, [settings.data, form]);
  function set(k, v) {
    setForm({ ...form, [k]: v });
  }
  async function save(e) {
    e.preventDefault();
    await perform(async () => {
      await api("/settings", {
        method: "PUT",
        body: {
          ...form,
          test_recipient_phones: (form.test_phones_text || "")
            .split(/[,\n]/)
            .map((p) => p.trim())
            .filter(Boolean),
        },
      });
      setForm({ ...form, app_secret: "", access_token: "" });
      settings.refresh();
    }, "Integration settings saved.");
  }
  async function sync() {
    await perform(async () => {
      const r = await api("/templates/sync", { method: "POST" });
      catalogue.refresh();
      return r;
    }, "Meta template status refreshed.");
  }
  async function uploadAll() {
    await perform(async () => {
      for (const b of catalogue.data.bindings) {
        const campaign = catalogue.data.campaigns.find((c) => c.key === b.campaign_key);
        if (!b.media_id && campaign?.languages[b.language]?.header_format !== "NONE")
          await api("/bindings/" + b.id + "/media", { method: "POST" });
      }
      catalogue.refresh();
    }, "Missing campaign images uploaded.");
  }
  const bindings = catalogue.data?.bindings || [];
  const approved = bindings.filter(
    (b) => b.status === "APPROVED" && !b.match_error,
  ).length;
  return (
    <>
      <PageHead
        title="Connect the dots"
        action={
          <button className="secondary" disabled={busy} onClick={sync}>
            <RefreshCw size={16} />
            {busy ? "Working…" : "Sync Meta templates"}
          </button>
        }
      >
        Manage your WhatsApp connection, approved templates and campaign images.
      </PageHead>
      <ErrorLine error={settings.error || catalogue.error} />
      <div className="callout">
        <ShieldCheck size={20} />
        <div>
          <strong>
            Number quality:{" "}
            {settings.data?.phone_health?.rating || "Not checked"}
          </strong>
          <p className="muted">
            Informational only. Number quality does not block or pause
            campaigns.
          </p>
          <small>
            Checked: {date(settings.data?.phone_health?.checked_at)}
            {settings.data?.phone_health?.error
              ? " · " + settings.data.phone_health.error
              : ""}
          </small>
        </div>
        <button
          className="secondary small-button"
          disabled={busy}
          onClick={() =>
            perform(async () => {
              await api("/phone-health/refresh", { method: "POST" });
              settings.refresh();
            }, "Number quality refreshed.")
          }
        >
          Refresh quality
        </button>
      </div>
      {form && (
        <div className="integration-grid">
          <section className="panel">
            <div className="section-title">
              <h2>WhatsApp connection</h2>
              <ShieldCheck size={20} />
            </div>
            <form onSubmit={save}>
              <Field label="Public HTTPS origin">
                <input
                  value={form.public_base_url}
                  onChange={(e) => set("public_base_url", e.target.value)}
                />
              </Field>
              <div className="form-grid">
                <Field label="Phone Number ID">
                  <input
                    value={form.phone_number_id}
                    onChange={(e) => set("phone_number_id", e.target.value)}
                  />
                </Field>
                <Field label="WhatsApp Business Account ID">
                  <input
                    value={form.waba_id}
                    onChange={(e) => set("waba_id", e.target.value)}
                  />
                </Field>
              </div>
              <Field
                label="Meta App Secret"
                hint={
                  settings.data?.app_secret_configured
                    ? "Configured. Leave blank to keep the saved value."
                    : "Required to verify incoming webhook signatures."
                }
              >
                <input
                  type="password"
                  autoComplete="new-password"
                  value={form.app_secret}
                  onChange={(e) => set("app_secret", e.target.value)}
                  placeholder="Enter only to replace"
                />
              </Field>
              <Field
                label="WhatsApp access token"
                hint={
                  settings.data?.access_token_configured
                    ? "Configured. Leave blank to keep the saved value."
                    : "Required for sending, templates and media."
                }
              >
                <input
                  type="password"
                  autoComplete="new-password"
                  value={form.access_token}
                  onChange={(e) => set("access_token", e.target.value)}
                  placeholder="Enter only to replace"
                />
              </Field>
              <Field
                label="Internal test WhatsApp numbers"
                hint="Up to 10 team numbers, with country codes, separated by commas. Internal test campaigns can bypass only the campaign cooldown for these numbers."
              >
                <textarea
                  value={form.test_phones_text || ""}
                  onChange={(e) => set("test_phones_text", e.target.value)}
                  rows={2}
                  placeholder="+91… , +91…"
                />
              </Field>
              <label className="check">
                <input
                  type="checkbox"
                  checked={form.sending_enabled}
                  onChange={(e) => set("sending_enabled", e.target.checked)}
                />
                Enable live sending
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={form.global_pause}
                  onChange={(e) => set("global_pause", e.target.checked)}
                />
                Pause all outbound campaign sending
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={form.general_subtypes_confirmed}
                  onChange={(e) =>
                    set("general_subtypes_confirmed", e.target.checked)
                  }
                />
                General insurance includes Vehicle, Home, Travel and Business
                cover.
              </label>
              <button className="primary" disabled={busy}>
                <Check size={15} />
                Save integration
              </button>
            </form>
          </section>
          <div>
            <section className="panel">
              <h2>Webhook setup</h2>
              <p className="muted">
                Use these values in your Meta app’s WhatsApp configuration.
              </p>
              <Field label="Callback URL">
                <input readOnly value={settings.data?.callback_url || ""} />
              </Field>
              <Field label="Verify token">
                <input
                  type={showToken ? "text" : "password"}
                  readOnly
                  value={settings.data?.verify_token || ""}
                />
              </Field>
              <div className="button-row">
                <button
                  className="secondary small-button"
                  onClick={() => setShowToken(!showToken)}
                >
                  {showToken ? "Hide token" : "Show token"}
                </button>
                <button
                  className="secondary small-button"
                  onClick={() =>
                    perform(async () => {
                      await navigator.clipboard.writeText(
                        settings.data.verify_token,
                      );
                    }, "Verify token copied.")
                  }
                >
                  Copy token
                </button>
              </div>
              <small className="muted">
                The verify token, Meta App Secret and access token serve
                separate purposes.
              </small>
            </section>
            <section className="panel connection-summary">
              <div className="eyebrow">TEMPLATE READINESS</div>
              <strong>
                {approved}
                <span> / {bindings.length}</span>
              </strong>
              <p>Approved language versions matching your flows</p>
              <div className="status-row">
                <Badge
                  tone={
                    settings.data?.app_secret_configured ? "green" : "amber"
                  }
                >
                  App Secret{" "}
                  {settings.data?.app_secret_configured
                    ? "configured"
                    : "missing"}
                </Badge>
                <Badge
                  tone={
                    settings.data?.access_token_configured ? "green" : "amber"
                  }
                >
                  Access token{" "}
                  {settings.data?.access_token_configured
                    ? "configured"
                    : "missing"}
                </Badge>
                <Badge>
                  {bindings.filter((b) => b.media_id).length} images uploaded
                </Badge>
              </div>
            </section>
          </div>
        </div>
      )}
      <section className="panel">
        <div className="section-title">
          <div>
            <h2>Template-to-flow mapping</h2>
            <p className="muted">
              {catalogue.data?.campaigns.length || 0} campaigns ·{" "}
              {bindings.length} language versions. Body, footer and button order
              must match each associated flow.
            </p>
          </div>
          <button
            className="secondary"
            disabled={busy || !bindings.length}
            onClick={uploadAll}
          >
            <Upload size={16} />
            Upload missing images
          </button>
        </div>
        <div className="table-wrap">
          <table className="bindings-table">
            <thead>
              <tr>
                <th>Campaign / language</th>
                <th>Meta name / language code</th>
                <th>Approval & content</th>
                <th>Image</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {bindings.map((b) => (
                <BindingRow
                  key={b.id}
                  binding={b}
                  campaign={catalogue.data.campaigns.find(
                    (c) => c.key === b.campaign_key,
                  )}
                  refresh={catalogue.refresh}
                />
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
function Team() {
  const users = useData("/users", 10000),
    audit = useData("/audit", 10000);
  const [form, setForm] = useState({
    name: "",
    email: "",
    role: "executive",
    password: "",
  });
  const { busy, perform } = useAction();
  return (
    <>
      <PageHead title="Your team, connected">
        Give managers campaign access and executives access to assigned
        conversations.
      </PageHead>
      <ErrorLine error={users.error || audit.error} />
      <div className="integration-grid">
        <section className="panel">
          <h2>Team members</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                </tr>
              </thead>
              <tbody>
                {users.data?.map((u) => (
                  <tr key={u.id}>
                    <td>{u.name}</td>
                    <td>{u.email}</td>
                    <td>
                      <Badge>{u.role}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section className="panel">
          <h2>Add a team member</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              perform(async () => {
                await api("/users", { method: "POST", body: form });
                setForm({
                  name: "",
                  email: "",
                  role: "executive",
                  password: "",
                });
                users.refresh();
              }, "Team member created.");
            }}
          >
            {["name", "email", "password"].map((k) => (
              <Field key={k} label={pretty(k)}>
                <input
                  type={
                    k === "password"
                      ? "password"
                      : k === "email"
                        ? "email"
                        : "text"
                  }
                  minLength={k === "password" ? 12 : 1}
                  required
                  value={form[k]}
                  onChange={(e) => setForm({ ...form, [k]: e.target.value })}
                  autoComplete={k === "password" ? "new-password" : "off"}
                />
              </Field>
            ))}
            <Field label="Role">
              <select
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
              >
                <option value="executive">
                  Executive — assigned leads and conversations
                </option>
                <option value="manager">
                  Manager — campaigns, contacts and leads
                </option>
              </select>
            </Field>
            <button className="primary" disabled={busy}>
              <Users size={15} />
              Create member
            </button>
          </form>
        </section>
      </div>
      <section className="panel">
        <h2>Recent activity</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Action</th>
                <th>Record</th>
              </tr>
            </thead>
            <tbody>
              {audit.data?.map((a) => (
                <tr key={a.id}>
                  <td>{date(a.created_at)}</td>
                  <td>{a.action}</td>
                  <td>{a.target || "Integration settings"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
const pages = {
  overview: Overview,
  campaigns: Campaigns,
  imports: Imports,
  leads: Leads,
  inbox: Inbox,
  lab: TestLab,
  integration: Integration,
  team: Team,
};
const nav = [
  ["overview", "Overview", LayoutDashboard],
  ["campaigns", "Campaigns", Send],
  ["imports", "Audience imports", Upload],
  ["leads", "Leads", BriefcaseBusiness],
  ["inbox", "Inbox", MessageSquare],
  ["lab", "Flow test lab", FlaskConical],
  ["integration", "WhatsApp setup", Settings],
  ["team", "Team & activity", ShieldCheck],
];
class ErrorBoundary extends React.Component {
  constructor(p) {
    super(p);
    this.state = { error: false };
  }
  static getDerivedStateFromError() {
    return { error: true };
  }
  render() {
    return this.state.error ? (
      <div className="panel">
        <h2>This view could not load.</h2>
        <p>Refresh the page and try again.</p>
        <button className="primary" onClick={() => location.reload()}>
          Reload
        </button>
      </div>
    ) : (
      this.props.children
    );
  }
}
function App() {
  const [user, setUser] = useState(null),
    [loading, setLoading] = useState(true),
    [page, setPage] = useState(location.hash.slice(1) || "overview"),
    [toast, setToast] = useState(null),
    [batchId, setBatchId] = useState(""),
    [conversationId, setConversationId] = useState("");
  const notify = useCallback(
    (text, error = false) => setToast({ text, error }),
    [],
  );
  useEffect(() => {
    api("/auth/me")
      .then((r) => {
        csrf = r.csrf;
        setUser(r.user);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
    const expired = () => {
      csrf = "";
      setUser(null);
    };
    window.addEventListener("session-expired", expired);
    return () => window.removeEventListener("session-expired", expired);
  }, []);
  useEffect(() => {
    const change = () => {
      if (location.hash === "#customers") {
        window.history.replaceState(null, "", "#overview");
      }
      setPage(location.hash.slice(1) || "overview");
    };
    change();
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    if (toast) {
      const timer = setTimeout(
        () => setToast(null),
        toast.error ? 15000 : 6000,
      );
      return () => clearTimeout(timer);
    }
  }, [toast]);
  function navigate(p) {
    setPage(p);
    location.hash = p;
  }
  if (loading)
    return (
      <div className="loading-screen">
        <img
          className="brand-logo"
          src="/brand/logo.png?v=moneyfriend-20261006"
          alt="Money Friend"
        />
        <p>Opening your workspace…</p>
      </div>
    );
  if (!user) return <Login onLogin={setUser} />;
  const visible = nav.filter(([p]) =>
    user.role === "executive"
      ? ["overview", "leads", "inbox"].includes(p)
      : user.role === "manager"
        ? !["integration", "team"].includes(p)
        : true,
  );
  const active = visible.some(([p]) => p === page) ? page : "overview";
  const Page = pages[active];
  const context = {
    user,
    notify,
    navigate,
    batchId,
    setBatchId,
    conversationId,
    setConversationId,
  };
  return (
    <AppContext.Provider value={context}>
      <div className="app-shell">
        <aside className="sidebar">
          <a className="brand" href="#overview">
            <img
              className="brand-logo"
              src="/brand/logo.png?v=moneyfriend-20261006"
              alt="Money Friend — Your Financial Companion"
            />
          </a>
          <span className="sidebar-label">WORKSPACE</span>
          <nav>
            {visible.map(([p, label, Icon]) => (
              <button
                key={p}
                className={active === p ? "active" : ""}
                onClick={() => navigate(p)}
              >
                <Icon size={18} />
                <span>{label}</span>
                {active === p && <ChevronRight size={14} />}
              </button>
            ))}
          </nav>
          <div className="sidebar-bottom">
            <div className="user-card">
              <span className="avatar">{user.name[0]}</span>
              <div>
                <strong>{user.name}</strong>
                <small>{user.role}</small>
              </div>
            </div>
            <button
              className="logout"
              onClick={async () => {
                try {
                  await api("/auth/logout", { method: "POST" });
                  csrf = "";
                  setUser(null);
                } catch (e) {
                  notify(e.message, true);
                }
              }}
            >
              <LogOut size={16} />
              Sign out
            </button>
          </div>
        </aside>
        <div className="workspace">
          <header className="topbar">
            <span>
              Money Friend <ChevronRight size={13} />{" "}
              {visible.find(([p]) => p === active)?.[1]}
            </span>
            <div>
              <span className="connection-dot" />
              Local workspace<Badge>EN / हिंदी</Badge>
            </div>
          </header>
          <main>
            <ErrorBoundary key={active}>
              <Page />
            </ErrorBoundary>
          </main>
          <footer>
            MONEY FRIEND<span>Your Financial Companion</span>
          </footer>
        </div>
      </div>
      {toast && (
        <div role="status" className={"toast " + (toast.error ? "error" : "")}>
          <span>
            {toast.error ? <AlertTriangle size={18} /> : <Check size={18} />}
          </span>
          {toast.text}
          <button title="Dismiss notification" onClick={() => setToast(null)}>
            <X size={16} />
          </button>
        </div>
      )}
    </AppContext.Provider>
  );
}
createRoot(document.getElementById("root")).render(<App />);
