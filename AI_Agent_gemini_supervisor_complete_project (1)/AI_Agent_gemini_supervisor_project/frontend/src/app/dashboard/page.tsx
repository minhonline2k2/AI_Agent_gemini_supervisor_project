'use client';
import { useState, useEffect, useCallback } from "react";
import {
  AlertTriangle, CheckCircle, XCircle, Clock, Activity, Shield,
  ChevronRight, RefreshCw, Terminal, FileText, History, Server,
  ChevronDown, ChevronUp, X, Check, Loader2, ArrowLeft,
  BarChart3, List,
} from "lucide-react";

// =====================================================================
// CONFIG
// =====================================================================
const API_BASE = "/api/v1";

// =====================================================================
// MOCK DATA — supervisor-specific, dùng khi chưa có backend
// =====================================================================
const MOCK_STATS = { total: 4, active: 3, pending_approvals: 2 };

const MOCK_INCIDENTS = [
  {
    id: "inc-001", incident_number: "INC-20260408-103022",
    title: "Supervisor FATAL: mypoint_sms_admin_api on mypoint-api1m",
    status: "action_proposed", severity: "critical",
    alert_type: "SupervisorServiceDown", instance: "mypoint-api1m:19100",
    llm_confidence: 0.88, created_at: "2026-04-08T10:30:22Z", updated_at: "2026-04-08T10:31:05Z",
  },
  {
    id: "inc-002", incident_number: "INC-20260408-091500",
    title: "Supervisor STOPPED: mypoint_payment_api on mypoint-api1m",
    status: "executed", severity: "warning",
    alert_type: "SupervisorServiceDown", instance: "mypoint-api1m:19100",
    llm_confidence: 0.92, created_at: "2026-04-08T09:15:00Z", updated_at: "2026-04-08T09:20:30Z",
  },
  {
    id: "inc-003", incident_number: "INC-20260408-081200",
    title: "Supervisor EXITED: mypoint_worker on mypoint-api2m",
    status: "evidence_collecting", severity: "critical",
    alert_type: "SupervisorServiceDown", instance: "mypoint-api2m:19100",
    llm_confidence: null, created_at: "2026-04-08T08:12:00Z", updated_at: "2026-04-08T08:12:05Z",
  },
  {
    id: "inc-004", incident_number: "INC-20260407-221000",
    title: "Supervisor STOPPED: mypoint_report_api on mypoint-api1m",
    status: "resolved", severity: "warning",
    alert_type: "SupervisorServiceDown", instance: "mypoint-api1m:19100",
    llm_confidence: 0.78, created_at: "2026-04-07T22:10:00Z", updated_at: "2026-04-07T22:25:00Z",
  },
];

const MOCK_DETAIL: any = {
  incident: {
    id: "inc-001", incident_number: "INC-20260408-103022",
    title: "Supervisor FATAL: mypoint_sms_admin_api on mypoint-api1m",
    status: "action_proposed", severity: "critical",
    alert_type: "SupervisorServiceDown", instance: "mypoint-api1m:19100",
    agent_id: "supervisor-alert-agent",
    root_cause_summary: "Process bị FATAL do Redis DOWN (Connection refused :6379). Process thử restart 3 lần liên tiếp rồi vào FATAL state.",
    llm_confidence: 0.88,
    created_at: "2026-04-08T10:30:22Z",
  },
  alerts: [{
    id: "a1", alert_name: "SupervisorServiceDown",
    severity: "critical", status: "firing", received_at: "2026-04-08T10:30:22Z",
  }],
  evidence: [
    { id: "e1", command_id: "daemon_status", command_text: "systemctl is-active supervisor", output: "active", exit_code: 0, duration_ms: 42, collected_at: "2026-04-08T10:30:25Z" },
    { id: "e2", command_id: "supervisorctl_status", command_text: "supervisorctl status",
      output: "mypoint_sms_admin_api     FATAL     Exited too quickly (exit status 1)\nmypoint_payment_api      RUNNING   pid 12456, uptime 1:23:45\nmypoint_worker           RUNNING   pid 12890, uptime 2:10:30",
      exit_code: 0, duration_ms: 180, collected_at: "2026-04-08T10:30:26Z" },
    { id: "e3", command_id: "tail_err_log",
      command_text: "tail -n 200 /var/log/mypoint_sms_admin_api/mypoint_sms_admin_api.err.log",
      output: "2026-04-08 10:28:01 ERROR redis.exceptions.ConnectionError: Error 111 connecting to 127.0.0.1:6379. Connection refused.\n2026-04-08 10:28:01 CRITICAL Application failed to connect to Redis, exiting.\n2026-04-08 10:29:02 CRITICAL Max retries exceeded. Shutting down.",
      exit_code: 0, duration_ms: 95, collected_at: "2026-04-08T10:30:27Z" },
    { id: "e4", command_id: "check_redis", command_text: "redis-cli -h 127.0.0.1 ping 2>&1",
      output: "Could not connect to Redis at 127.0.0.1:6379: Connection refused",
      exit_code: 1, duration_ms: 3001, collected_at: "2026-04-08T10:30:28Z" },
    { id: "e5", command_id: "check_mariadb", command_text: "mysqladmin ping -h 127.0.0.1 --connect-timeout=3 2>&1",
      output: "mysqld is alive", exit_code: 0, duration_ms: 12, collected_at: "2026-04-08T10:30:29Z" },
    { id: "e6", command_id: "restart_history",
      command_text: "grep -i 'mypoint_sms_admin_api' /var/log/supervisor/supervisord.log | tail -40",
      output: "2026-04-08 10:28:01 INFO exited: mypoint_sms_admin_api (exit status 1; not expected)\n2026-04-08 10:28:11 INFO spawned: mypoint_sms_admin_api with pid 22345\n2026-04-08 10:28:31 INFO exited: mypoint_sms_admin_api (exit status 1; not expected)\n2026-04-08 10:29:02 INFO gave up: mypoint_sms_admin_api entered FATAL state",
      exit_code: 0, duration_ms: 28, collected_at: "2026-04-08T10:30:30Z" },
    { id: "e7", command_id: "disk_usage", command_text: "df -h /var/log /opt /tmp",
      output: "Filesystem      Size  Used Avail Use%\n/dev/sda1        50G   22G   25G  47%",
      exit_code: 0, duration_ms: 8, collected_at: "2026-04-08T10:30:31Z" },
  ],
  llm_analysis: {
    summary: "Process mypoint_sms_admin_api bị FATAL vì không kết nối được Redis (Connection refused :6379). Redis DOWN trước khi alert 2 phút. Process thử restart 3 lần, mỗi lần thoát ngay với exit status 1, sau đó supervisor chuyển sang FATAL state.",
    root_causes: [
      {
        name: "Redis service DOWN — Connection refused 127.0.0.1:6379",
        confidence: 0.88,
        why: "redis-cli ping trả về Connection refused (exit 1). err.log ghi ConnectionError liên tục từ 10:28. Process restart 3 lần đều fail ngay trong <30s. MariaDB vẫn OK. Đây là nguyên nhân trực tiếp.",
        evidence_refs: ["check_redis", "tail_err_log", "restart_history"],
      },
      {
        name: "App thiếu graceful Redis retry (crash-fast thay vì backoff)",
        confidence: 0.40,
        why: "App thoát ngay khi không kết nối Redis thay vì đợi. Cần cấu hình retry/backoff dài hơn để chịu Redis restart tạm thời.",
        evidence_refs: ["tail_err_log"],
      },
    ],
    confidence: 0.88,
    category: "dependency_failure",
  },
  action_proposals: [
    {
      id: "ap-001", priority: 1,
      title: "Khởi động lại Redis",
      description: "Redis đang DOWN là nguyên nhân gốc. Start Redis trước, verify ping OK.",
      commands: ["systemctl start redis", "sleep 3", "redis-cli ping"],
      expected_effect: "Redis UP → mypoint_sms_admin_api có thể auto-restart hoặc được start thủ công",
      rollback_commands: ["systemctl stop redis"],
      status: "pending", created_at: "2026-04-08T10:31:05Z",
    },
    {
      id: "ap-002", priority: 2,
      title: "Restart supervisor process",
      description: "Sau khi Redis OK, đưa process từ FATAL về RUNNING.",
      commands: ["supervisorctl start mypoint_sms_admin_api", "sleep 5", "supervisorctl status mypoint_sms_admin_api"],
      expected_effect: "Process: FATAL → RUNNING",
      rollback_commands: ["supervisorctl stop mypoint_sms_admin_api"],
      status: "pending", created_at: "2026-04-08T10:31:05Z",
    },
  ],
  approvals: [],
  execution_results: [],
  events: [
    { event_type: "alert_received", event_data: { service: "mypoint_sms_admin_api", value: "FATAL", server: "mypoint-api1m:19100" }, created_at: "2026-04-08T10:30:22Z" },
    { event_type: "evidence_collection_started", event_data: { service: "mypoint_sms_admin_api" }, created_at: "2026-04-08T10:30:24Z" },
    { event_type: "evidence_collected", event_data: { commands_count: 7 }, created_at: "2026-04-08T10:30:32Z" },
    { event_type: "llm_analysis_started", event_data: { model: "qwen2.5:14b" }, created_at: "2026-04-08T10:30:33Z" },
    { event_type: "llm_analysis_completed", event_data: { confidence: 0.88, category: "dependency_failure", num_actions: 2 }, created_at: "2026-04-08T10:31:05Z" },
  ],
};

const MOCK_AUDIT = [
  { id: "au1", event_type: "incident_created", entity_type: "incident", actor: "system", action: "create", details: { service: "mypoint_sms_admin_api", value: "FATAL" }, created_at: "2026-04-08T10:30:22Z" },
  { id: "au2", event_type: "evidence_collected", entity_type: "incident", actor: "system", action: "collect", details: { commands_count: 7 }, created_at: "2026-04-08T10:30:32Z" },
  { id: "au3", event_type: "llm_analysis_completed", entity_type: "incident", actor: "system", action: "analyze", details: { confidence: 0.88, model: "qwen2.5:14b" }, created_at: "2026-04-08T10:31:05Z" },
  { id: "au4", event_type: "action_proposals_created", entity_type: "incident", actor: "system", action: "create", details: { count: 2 }, created_at: "2026-04-08T10:31:06Z" },
];

// =====================================================================
// API HELPERS
// =====================================================================
async function api(path: string, opts: RequestInit = {}): Promise<any> {
  try {
    const r = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" }, ...opts,
    });
    if (r.ok) return await r.json();
    throw new Error(`HTTP ${r.status}`);
  } catch { return null; }
}

const fmtTime = (s: string | null) => {
  if (!s) return "—";
  try { return new Date(s).toLocaleString("vi-VN", { hour12: false }); } catch { return s; }
};
const fmtShort = (s: string | null) => {
  if (!s) return "—";
  try { return new Date(s).toLocaleTimeString("vi-VN", { hour12: false }); } catch { return s; }
};

// =====================================================================
// UI PRIMITIVES
// =====================================================================
const sevColor: Record<string, string> = {
  critical: "bg-red-600", warning: "bg-amber-500", info: "bg-blue-500",
};

const statusConfig: Record<string, { color: string; icon: any; label: string }> = {
  new:                  { color: "bg-gray-500",    icon: Clock,         label: "New" },
  evidence_collecting:  { color: "bg-blue-500",    icon: Loader2,       label: "Collecting" },
  evidence_collected:   { color: "bg-blue-600",    icon: CheckCircle,   label: "Collected" },
  analyzing:            { color: "bg-purple-500",  icon: Loader2,       label: "Analyzing" },
  analysis_failed:      { color: "bg-red-500",     icon: XCircle,       label: "Failed" },
  action_proposed:      { color: "bg-amber-500",   icon: AlertTriangle, label: "Pending Action" },
  approved:             { color: "bg-green-500",   icon: Check,         label: "Approved" },
  dispatched:           { color: "bg-cyan-500",    icon: Activity,      label: "Dispatched" },
  executing:            { color: "bg-cyan-600",    icon: Loader2,       label: "Executing" },
  executed:             { color: "bg-green-600",   icon: CheckCircle,   label: "Executed" },
  execution_failed:     { color: "bg-red-500",     icon: XCircle,       label: "Exec Failed" },
  resolved:             { color: "bg-green-700",   icon: CheckCircle,   label: "Resolved" },
  closed:               { color: "bg-gray-600",    icon: CheckCircle,   label: "Closed" },
  pending:              { color: "bg-amber-500",   icon: Clock,         label: "Pending" },
  canceled:             { color: "bg-gray-500",    icon: XCircle,       label: "Canceled" },
  failed:               { color: "bg-red-500",     icon: XCircle,       label: "Failed" },
};

function StatusBadge({ status }: { status: string }) {
  const cfg = statusConfig[status] || { color: "bg-gray-500", label: status, icon: Clock };
  const Icon = cfg.icon;
  const spin = ["evidence_collecting", "analyzing", "executing"].includes(status);
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium text-white ${cfg.color}`}>
      <Icon size={12} className={spin ? "animate-spin" : ""} />
      {cfg.label}
    </span>
  );
}

function SevBadge({ severity }: { severity: string }) {
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-bold text-white ${sevColor[severity] || "bg-gray-500"}`}>
      {(severity || "").toUpperCase()}
    </span>
  );
}

function ConfBar({ value }: { value: number | null }) {
  if (value == null) return <span className="text-gray-500 text-xs">N/A</span>;
  const pct = Math.round(value * 100);
  const col = pct >= 80 ? "bg-green-500" : pct >= 50 ? "bg-amber-500" : "bg-red-500";
  return (
    <div className="flex items-center gap-2">
      <div className="w-20 h-2 bg-gray-700 rounded-full overflow-hidden">
        <div className={`h-full ${col} rounded-full`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs font-mono text-gray-300">{pct}%</span>
    </div>
  );
}

// =====================================================================
// DASHBOARD PAGE
// =====================================================================
function DashboardPage({ stats, incidents, onNav }: {
  stats: any; incidents: any[]; onNav: (p: string, id?: string) => void;
}) {
  const active  = incidents.filter(i => !["resolved","closed"].includes(i.status));
  const pending = incidents.filter(i => i.status === "action_proposed");

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-white">Dashboard</h2>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: "Total Incidents",    val: stats.total,              icon: BarChart3,    bg: "from-slate-700 to-slate-800" },
          { label: "Active",             val: stats.active,             icon: Activity,     bg: "from-amber-700 to-amber-900" },
          { label: "Pending Approvals",  val: stats.pending_approvals,  icon: Shield,       bg: "from-red-700 to-red-900" },
          { label: "Resolved",           val: Math.max(0, stats.total - stats.active), icon: CheckCircle, bg: "from-green-700 to-green-900" },
        ].map((c, i) => (
          <div key={i} className={`rounded-lg p-4 bg-gradient-to-br ${c.bg} border border-gray-700`}>
            <div className="flex items-center justify-between">
              <c.icon size={20} className="text-gray-400" />
              <span className="text-2xl font-bold text-white">{c.val}</span>
            </div>
            <p className="text-xs text-gray-400 mt-1">{c.label}</p>
          </div>
        ))}
      </div>

      {pending.length > 0 && (
        <div className="bg-amber-900/30 border border-amber-700 rounded-lg p-4">
          <h3 className="text-amber-400 font-semibold text-sm flex items-center gap-2">
            <AlertTriangle size={16} /> Cần Approve ({pending.length})
          </h3>
          <div className="mt-2 space-y-2">
            {pending.map(inc => (
              <div key={inc.id} onClick={() => onNav("detail", inc.id)}
                className="flex items-center justify-between p-2 bg-gray-800 rounded cursor-pointer hover:bg-gray-700 transition">
                <div className="flex items-center gap-2">
                  <SevBadge severity={inc.severity} />
                  <span className="text-sm text-white truncate max-w-sm">{inc.title}</span>
                </div>
                <div className="flex items-center gap-2">
                  <ConfBar value={inc.llm_confidence} />
                  <ChevronRight size={16} className="text-gray-500" />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div>
        <h3 className="text-gray-300 font-semibold text-sm mb-3">Recent Incidents</h3>
        <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
          <table className="w-full text-sm">
            <thead><tr className="bg-gray-900 text-gray-400 text-xs uppercase">
              <th className="px-3 py-2 text-left">Number</th>
              <th className="px-3 py-2 text-left">Service</th>
              <th className="px-3 py-2 text-left">Instance</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2">Sev.</th>
              <th className="px-3 py-2">Conf.</th>
              <th className="px-3 py-2 text-right">Time</th>
            </tr></thead>
            <tbody>
              {active.concat(incidents.filter(i => ["resolved","closed"].includes(i.status)))
                .slice(0,10).map(inc => (
                <tr key={inc.id} onClick={() => onNav("detail", inc.id)}
                  className="border-t border-gray-700 hover:bg-gray-700 cursor-pointer transition">
                  <td className="px-3 py-2 font-mono text-xs text-cyan-400">
                    {inc.incident_number?.split("-").slice(-1)[0]}
                  </td>
                  <td className="px-3 py-2 flex items-center gap-1.5">
                    <Server size={14} className="text-gray-400 shrink-0" />
                    <span className="text-white text-xs truncate max-w-[200px]">
                      {inc.title.replace(/^Supervisor \w+:\s*/, "")}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-gray-300 font-mono text-xs">{inc.instance}</td>
                  <td className="px-3 py-2 text-center"><StatusBadge status={inc.status} /></td>
                  <td className="px-3 py-2 text-center"><SevBadge severity={inc.severity} /></td>
                  <td className="px-3 py-2 text-center"><ConfBar value={inc.llm_confidence} /></td>
                  <td className="px-3 py-2 text-right text-gray-400 text-xs">{fmtShort(inc.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

// =====================================================================
// INCIDENT DETAIL PAGE
// =====================================================================
function IncidentDetailPage({ incidentId, onNav }: {
  incidentId: string | null; onNav: (p: string, id?: string) => void;
}) {
  const [d, setD]       = useState<any>(null);
  const [tab, setTab]   = useState("rootcause");
  const [expandedEv, setExpandedEv] = useState<Record<string,boolean>>({});
  const [modal, setModal] = useState<any>(null);
  const [confirming, setConfirming] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      setLoading(true);
      const data = await api(`/incidents/${incidentId}`);
      setD(data || MOCK_DETAIL);
      setLoading(false);
    })();
  }, [incidentId]);

  const handleApproval = async (proposalId: string, decision: "approved"|"canceled") => {
    setConfirming(true);
    await api("/approvals", {
      method: "POST",
      body: JSON.stringify({ action_proposal_id: proposalId, decision, decided_by: "operator" }),
    });
    setD((prev: any) => ({
      ...prev,
      action_proposals: prev.action_proposals.map((p: any) =>
        p.id === proposalId
          ? { ...p, status: decision === "approved" ? "dispatched" : "canceled" }
          : p
      ),
      approvals: [...prev.approvals, {
        id: Date.now(), action_proposal_id: proposalId, decision,
        decided_by: "operator", decided_at: new Date().toISOString(),
      }],
    }));
    setModal(null);
    setConfirming(false);
  };

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <Loader2 className="animate-spin text-cyan-400" size={32} />
    </div>
  );
  if (!d) return <div className="text-red-400">Incident not found</div>;

  const inc = d.incident;
  const tabs = [
    { id: "rootcause", label: "Root Cause",  icon: Activity,     count: 0 },
    { id: "evidence",  label: "Evidence",    icon: Terminal,     count: d.evidence?.length || 0 },
    { id: "actions",   label: "Actions",     icon: Shield,       count: d.action_proposals?.length || 0 },
    { id: "execution", label: "Execution",   icon: CheckCircle,  count: d.execution_results?.length || 0 },
    { id: "timeline",  label: "Timeline",    icon: History,      count: d.events?.length || 0 },
  ];

  return (
    <div className="space-y-4">
      <button onClick={() => onNav("dashboard")}
        className="flex items-center gap-1 text-sm text-gray-400 hover:text-white transition">
        <ArrowLeft size={16} /> Back
      </button>

      {/* Header */}
      <div className="bg-gray-800 rounded-lg border border-gray-700 p-4">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-lg font-bold text-white">{inc.incident_number}</h2>
          <StatusBadge status={inc.status} />
          <SevBadge severity={inc.severity} />
          {inc.llm_confidence != null && <ConfBar value={inc.llm_confidence} />}
        </div>
        <p className="text-sm text-gray-300 mt-1">{inc.title}</p>
        <div className="flex flex-wrap gap-4 mt-2 text-xs text-gray-500">
          <span>Agent: <span className="text-cyan-400">{inc.agent_id}</span></span>
          <span>Instance: <span className="text-gray-300 font-mono">{inc.instance}</span></span>
          <span>Created: {fmtTime(inc.created_at)}</span>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 overflow-x-auto">
        {tabs.map(t => (
          <button key={t.id} onClick={() => setTab(t.id)}
            className={`flex items-center gap-1.5 px-3 py-2 rounded-t text-xs font-medium transition whitespace-nowrap ${
              tab === t.id
                ? "bg-gray-800 text-white border-t-2 border-cyan-400"
                : "bg-gray-900 text-gray-400 hover:text-white"
            }`}>
            <t.icon size={14} />
            {t.label}
            {t.count > 0 && <span className="bg-gray-700 px-1.5 rounded text-xs">{t.count}</span>}
          </button>
        ))}
      </div>

      <div className="bg-gray-800 rounded-b-lg rounded-tr-lg border border-gray-700 p-4 min-h-[300px]">

        {/* ROOT CAUSE */}
        {tab === "rootcause" && (
          d.llm_analysis ? (
            <div className="space-y-4">
              <div className="bg-gray-900 rounded-lg p-4 border border-gray-600">
                <h3 className="text-cyan-400 font-semibold text-sm mb-2">Summary</h3>
                <p className="text-gray-200 text-sm leading-relaxed">{d.llm_analysis.summary}</p>
                {d.llm_analysis.category && (
                  <div className="mt-2 flex items-center gap-2">
                    <span className="text-xs text-gray-500">Category:</span>
                    <span className="px-2 py-0.5 bg-gray-700 text-cyan-300 rounded text-xs font-mono">
                      {d.llm_analysis.category}
                    </span>
                  </div>
                )}
              </div>
              {d.llm_analysis.root_causes?.map((rc: any, i: number) => (
                <div key={i} className="bg-gray-900 rounded-lg p-4 border-l-4"
                  style={{ borderColor: rc.confidence >= 0.7 ? "#22c55e" : rc.confidence >= 0.4 ? "#f59e0b" : "#ef4444" }}>
                  <div className="flex items-center justify-between mb-2">
                    <h4 className="text-white font-semibold text-sm">#{i+1} {rc.name}</h4>
                    <ConfBar value={rc.confidence} />
                  </div>
                  <p className="text-gray-300 text-sm mb-2">{rc.why}</p>
                  <div className="flex flex-wrap gap-1">
                    {rc.evidence_refs?.map((ref: string, j: number) => (
                      <span key={j} className="px-2 py-0.5 bg-gray-700 text-gray-300 rounded text-xs font-mono">
                        {ref}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center h-40 text-gray-500">
              <Loader2 size={24} className="animate-spin mb-2" />
              <p className="text-sm">Đang chờ LLM phân tích...</p>
            </div>
          )
        )}

        {/* EVIDENCE */}
        {tab === "evidence" && (
          <div className="space-y-2">
            {d.evidence?.map((ev: any) => {
              const open = expandedEv[ev.id];
              return (
                <div key={ev.id} className="bg-gray-900 rounded border border-gray-700">
                  <button onClick={() => setExpandedEv(p => ({ ...p, [ev.id]: !p[ev.id] }))}
                    className="w-full flex items-center justify-between p-3 text-left">
                    <div className="flex items-center gap-2">
                      <Terminal size={14} className="text-cyan-400" />
                      <span className="text-sm font-mono text-white">{ev.command_id}</span>
                      <span className={`text-xs ${ev.exit_code === 0 ? "text-green-400" : "text-red-400"}`}>
                        exit:{ev.exit_code}
                      </span>
                      <span className="text-xs text-gray-500">{ev.duration_ms}ms</span>
                    </div>
                    {open
                      ? <ChevronUp size={16} className="text-gray-400" />
                      : <ChevronDown size={16} className="text-gray-400" />
                    }
                  </button>
                  {open && (
                    <div className="px-3 pb-3">
                      <div className="text-xs text-gray-400 mb-1 font-mono">$ {ev.command_text}</div>
                      <pre className="bg-black rounded p-3 text-xs text-green-300 font-mono overflow-x-auto max-h-60 whitespace-pre-wrap">
                        {ev.output}
                      </pre>
                    </div>
                  )}
                </div>
              );
            })}
            {!d.evidence?.length && <p className="text-gray-500 text-sm">Chưa có evidence.</p>}
          </div>
        )}

        {/* ACTIONS */}
        {tab === "actions" && (
          <div className="space-y-3">
            {d.action_proposals?.map((act: any) => (
              <div key={act.id} className="bg-gray-900 rounded-lg p-4 border border-gray-700">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <span className="bg-cyan-700 text-white text-xs font-bold px-2 py-0.5 rounded">#{act.priority}</span>
                    <h4 className="text-white font-semibold text-sm">{act.title}</h4>
                  </div>
                  <StatusBadge status={act.status} />
                </div>
                <p className="text-gray-300 text-sm mb-3">{act.description}</p>
                <div className="bg-black rounded p-2 mb-2">
                  <p className="text-xs text-gray-500 mb-1">Commands:</p>
                  {act.commands?.map((c: string, i: number) => (
                    <div key={i} className="text-xs font-mono text-green-300">$ {c}</div>
                  ))}
                </div>
                <div className="text-xs mb-3">
                  <span className="text-gray-500">Expected: </span>
                  <span className="text-gray-300">{act.expected_effect}</span>
                </div>
                {act.rollback_commands?.length > 0 && (
                  <div className="text-xs mb-3">
                    <span className="text-gray-500">Rollback: </span>
                    {act.rollback_commands.map((c: string, i: number) => (
                      <span key={i} className="font-mono text-amber-300">{c} </span>
                    ))}
                  </div>
                )}
                {act.status === "pending" && (
                  <div className="flex gap-2 pt-2 border-t border-gray-700">
                    <button onClick={() => setModal({ type: "approve", proposal: act })}
                      className="flex items-center gap-1.5 px-4 py-2 bg-green-600 hover:bg-green-500 text-white text-sm font-medium rounded transition">
                      <Check size={16} /> Approve
                    </button>
                    <button onClick={() => setModal({ type: "cancel", proposal: act })}
                      className="flex items-center gap-1.5 px-4 py-2 bg-red-700 hover:bg-red-600 text-white text-sm font-medium rounded transition">
                      <X size={16} /> Cancel
                    </button>
                  </div>
                )}
              </div>
            ))}
            {!d.action_proposals?.length && <p className="text-gray-500 text-sm">Chưa có action proposals.</p>}
          </div>
        )}

        {/* EXECUTION */}
        {tab === "execution" && (
          <div className="space-y-3">
            {d.execution_results?.length > 0 ? (
              d.execution_results.map((r: any, i: number) => (
                <div key={i} className="bg-gray-900 rounded border border-gray-700 p-3">
                  <div className="flex items-center gap-2 mb-2">
                    <span className={`text-xs font-bold ${r.exit_code === 0 ? "text-green-400" : "text-red-400"}`}>
                      {r.exit_code === 0 ? "SUCCESS" : "FAILED"}
                    </span>
                    <span className="text-xs font-mono text-gray-400">{r.command_text}</span>
                    <span className="text-xs text-gray-500">{r.duration_ms}ms</span>
                  </div>
                  <pre className="bg-black rounded p-2 text-xs text-green-300 font-mono overflow-x-auto max-h-40">{r.output}</pre>
                </div>
              ))
            ) : (
              <div className="flex flex-col items-center justify-center h-40 text-gray-500">
                <Terminal size={24} className="mb-2" />
                <p className="text-sm">Chưa có kết quả execution.</p>
                <p className="text-xs mt-1">Action cần được Approve trước khi thực thi.</p>
              </div>
            )}
            {d.approvals?.length > 0 && (
              <div className="mt-4">
                <h4 className="text-gray-400 text-xs font-semibold mb-2 uppercase">Approval History</h4>
                {d.approvals.map((ap: any, i: number) => (
                  <div key={i} className="flex items-center gap-2 text-xs py-1">
                    {ap.decision === "approved"
                      ? <Check size={12} className="text-green-400" />
                      : <X size={12} className="text-red-400" />}
                    <span className="text-gray-300">{ap.decided_by}</span>
                    <span className={ap.decision === "approved" ? "text-green-400" : "text-red-400"}>
                      {ap.decision}
                    </span>
                    <span className="text-gray-500">{fmtTime(ap.decided_at)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TIMELINE */}
        {tab === "timeline" && (
          <div className="space-y-0">
            {d.events?.map((ev: any, i: number) => (
              <div key={i} className="flex gap-3 pb-4">
                <div className="flex flex-col items-center">
                  <div className="w-2.5 h-2.5 rounded-full bg-cyan-400 mt-1" />
                  {i < d.events.length - 1 && <div className="w-0.5 flex-1 bg-gray-700 mt-1" />}
                </div>
                <div>
                  <p className="text-sm text-white font-medium">{ev.event_type.replace(/_/g, " ")}</p>
                  <p className="text-xs text-gray-500">{fmtTime(ev.created_at)}</p>
                  {ev.event_data && Object.keys(ev.event_data).length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-1">
                      {Object.entries(ev.event_data).map(([k, v]) => (
                        <span key={k} className="text-xs bg-gray-700 px-1.5 py-0.5 rounded text-gray-300">
                          {k}: {JSON.stringify(v)}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Approval Modal */}
      {modal && (
        <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
          <div className="bg-gray-800 rounded-lg border border-gray-600 max-w-md w-full p-6">
            <div className="flex items-center gap-2 mb-4">
              {modal.type === "approve"
                ? <AlertTriangle size={20} className="text-amber-400" />
                : <XCircle size={20} className="text-red-400" />}
              <h3 className="text-white font-bold">
                {modal.type === "approve" ? "Xác nhận Approve" : "Xác nhận Cancel"}
              </h3>
            </div>
            <div className="bg-gray-900 rounded p-3 mb-4">
              <p className="text-sm text-white font-medium mb-2">{modal.proposal.title}</p>
              {modal.type === "approve" && (
                <>
                  <p className="text-xs text-gray-400 mb-1">
                    Sẽ thực thi trên: <span className="text-cyan-400 font-mono">{inc.instance}</span>
                  </p>
                  <div className="mt-2">
                    {modal.proposal.commands?.map((c: string, i: number) => (
                      <div key={i} className="text-xs font-mono text-amber-300 bg-black rounded px-2 py-1 mt-1">
                        $ {c}
                      </div>
                    ))}
                  </div>
                </>
              )}
              {modal.type === "cancel" && (
                <p className="text-sm text-gray-400">Action này sẽ KHÔNG được thực thi.</p>
              )}
            </div>
            <div className="flex gap-2 justify-end">
              <button onClick={() => setModal(null)}
                className="px-4 py-2 bg-gray-700 hover:bg-gray-600 text-white text-sm rounded transition">
                Hủy
              </button>
              <button
                onClick={() => handleApproval(modal.proposal.id, modal.type === "approve" ? "approved" : "canceled")}
                disabled={confirming}
                className={`flex items-center gap-1.5 px-4 py-2 text-white text-sm font-medium rounded transition ${
                  modal.type === "approve" ? "bg-green-600 hover:bg-green-500" : "bg-red-600 hover:bg-red-500"
                }`}>
                {confirming
                  ? <Loader2 size={14} className="animate-spin" />
                  : modal.type === "approve" ? <Check size={14} /> : <X size={14} />}
                {confirming ? "Processing..." : modal.type === "approve" ? "Confirm Approve" : "Confirm Cancel"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// =====================================================================
// AUDIT PAGE
// =====================================================================
function AuditPage() {
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    (async () => {
      const data = await api("/audit");
      setLogs(data || MOCK_AUDIT);
      setLoading(false);
    })();
  }, []);

  const evColor: Record<string, string> = {
    incident_created:        "text-blue-400",
    evidence_collected:      "text-cyan-400",
    llm_analysis_completed:  "text-purple-400",
    action_proposals_created:"text-amber-400",
    action_approved:         "text-green-500",
    action_canceled:         "text-red-400",
    status_changed:          "text-gray-300",
  };

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-white flex items-center gap-2">
        <FileText size={20} /> Audit Log
      </h2>
      {loading ? <Loader2 className="animate-spin text-cyan-400" /> : (
        <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
          <table className="w-full text-xs">
            <thead><tr className="bg-gray-900 text-gray-400 uppercase">
              <th className="px-3 py-2 text-left">Time</th>
              <th className="px-3 py-2 text-left">Event</th>
              <th className="px-3 py-2 text-left">Actor</th>
              <th className="px-3 py-2 text-left">Details</th>
            </tr></thead>
            <tbody>
              {logs.map((l, i) => (
                <tr key={i} className="border-t border-gray-700">
                  <td className="px-3 py-2 text-gray-400 whitespace-nowrap">{fmtTime(l.created_at)}</td>
                  <td className={`px-3 py-2 font-medium ${evColor[l.event_type] || "text-gray-300"}`}>{l.event_type}</td>
                  <td className="px-3 py-2 text-gray-300">{l.actor}</td>
                  <td className="px-3 py-2 text-gray-500 max-w-xs truncate">{JSON.stringify(l.details)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// =====================================================================
// MAIN APP
// =====================================================================
export default function App() {
  const [page, setPage]         = useState("dashboard");
  const [selectedId, setSelectedId] = useState<string|null>(null);
  const [stats, setStats]       = useState<any>(MOCK_STATS);
  const [incidents, setIncidents] = useState<any[]>(MOCK_INCIDENTS);
  const [sideOpen, setSideOpen] = useState(true);

  const refresh = useCallback(async () => {
    const [s, inc] = await Promise.all([api("/incidents/stats"), api("/incidents")]);
    if (s)   setStats(s);
    if (inc) setIncidents(inc);
  }, []);

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 15000);
    return () => clearInterval(t);
  }, [refresh]);

  const nav = (p: string, id?: string) => {
    setPage(p === "detail" ? "detail" : p);
    setSelectedId(id || null);
  };

  const menuItems = [
    { id: "dashboard", label: "Dashboard",  icon: BarChart3 },
    { id: "incidents", label: "Incidents",  icon: List },
    { id: "audit",     label: "Audit Log",  icon: FileText },
  ];

  return (
    <div className="flex h-screen bg-gray-900 text-gray-200 overflow-hidden">
      {/* SIDEBAR */}
      <div className={`${sideOpen ? "w-56" : "w-14"} bg-gray-950 border-r border-gray-800 flex flex-col transition-all duration-200 shrink-0`}>
        <div className="p-3 border-b border-gray-800 flex items-center gap-2">
          <button onClick={() => setSideOpen(!sideOpen)} className="p-1 hover:bg-gray-800 rounded">
            <Server size={20} className="text-cyan-400" />
          </button>
          {sideOpen && <span className="text-sm font-bold text-white whitespace-nowrap">Supervisor Agent</span>}
        </div>
        <nav className="flex-1 p-2 space-y-1">
          {menuItems.map(m => (
            <button key={m.id} onClick={() => nav(m.id)}
              className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded text-sm transition ${
                page === m.id || (m.id === "incidents" && page === "detail")
                  ? "bg-gray-800 text-white"
                  : "text-gray-400 hover:bg-gray-800 hover:text-white"
              }`}>
              <m.icon size={18} />
              {sideOpen && <span>{m.label}</span>}
              {sideOpen && m.id === "incidents" && stats.pending_approvals > 0 && (
                <span className="ml-auto bg-red-600 text-white text-xs px-1.5 py-0.5 rounded-full">
                  {stats.pending_approvals}
                </span>
              )}
            </button>
          ))}
        </nav>
        {sideOpen && (
          <div className="p-3 border-t border-gray-800 text-xs text-gray-600">
            <p>Supervisor Alert Agent v3</p>
            <p className="text-gray-700">Ollama · qwen2.5:14b</p>
          </div>
        )}
      </div>

      {/* MAIN */}
      <div className="flex-1 flex flex-col overflow-hidden">
        <header className="h-12 border-b border-gray-800 flex items-center justify-between px-4 shrink-0 bg-gray-950">
          <h1 className="text-sm font-semibold text-gray-300">
            {page === "dashboard" && "Dashboard"}
            {page === "incidents" && "All Incidents"}
            {page === "detail"    && "Incident Detail"}
            {page === "audit"     && "Audit Log"}
          </h1>
          <div className="flex items-center gap-3">
            <button onClick={refresh}
              className="p-1.5 hover:bg-gray-700 rounded text-gray-400 hover:text-white transition"
              title="Refresh">
              <RefreshCw size={16} />
            </button>
            <div className="flex items-center gap-2 text-xs text-gray-400">
              <div className="w-2 h-2 rounded-full bg-green-400 animate-pulse" />
              <span>Connected</span>
            </div>
            <span className="text-xs bg-gray-700 px-2 py-1 rounded text-gray-300">operator</span>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          {page === "dashboard" && (
            <DashboardPage stats={stats} incidents={incidents} onNav={nav} />
          )}
          {page === "incidents" && (
            <div className="space-y-4">
              <h2 className="text-xl font-bold text-white">All Incidents</h2>
              <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
                <table className="w-full text-sm">
                  <thead><tr className="bg-gray-900 text-gray-400 text-xs uppercase">
                    <th className="px-3 py-2 text-left">Number</th>
                    <th className="px-3 py-2 text-left">Title</th>
                    <th className="px-3 py-2 text-left">Instance</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2">Sev.</th>
                    <th className="px-3 py-2">Conf.</th>
                    <th className="px-3 py-2 text-right">Created</th>
                  </tr></thead>
                  <tbody>
                    {incidents.map(inc => (
                      <tr key={inc.id} onClick={() => nav("detail", inc.id)}
                        className="border-t border-gray-700 hover:bg-gray-700 cursor-pointer transition">
                        <td className="px-3 py-2 font-mono text-xs text-cyan-400">{inc.incident_number}</td>
                        <td className="px-3 py-2 text-white text-xs max-w-xs truncate">{inc.title}</td>
                        <td className="px-3 py-2 text-gray-300 font-mono text-xs">{inc.instance}</td>
                        <td className="px-3 py-2 text-center"><StatusBadge status={inc.status} /></td>
                        <td className="px-3 py-2 text-center"><SevBadge severity={inc.severity} /></td>
                        <td className="px-3 py-2 text-center"><ConfBar value={inc.llm_confidence} /></td>
                        <td className="px-3 py-2 text-right text-gray-400 text-xs">{fmtTime(inc.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          {page === "detail" && (
            <IncidentDetailPage incidentId={selectedId} onNav={nav} />
          )}
          {page === "audit" && <AuditPage />}
        </main>
      </div>
    </div>
  );
}
