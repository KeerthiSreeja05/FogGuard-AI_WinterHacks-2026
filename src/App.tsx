import { useState, useEffect, useRef } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Bell,
  CalendarDays,
  Camera,
  CameraOff,
  CarFront,
  Check,
  ChevronDown,
  ChevronRight,
  ChevronsLeft,
  CircleCheck,
  CloudFog,
  Eye,
  Focus,
  History,
  Layers,
  Lock,
  Map as MapIcon,
  MapPin,
  Maximize,
  Menu,
  Minus,
  Navigation,
  Network,
  Pause,
  Play,
  Plus,
  Radio,
  RefreshCw,
  Search,
  ShieldCheck,
  Square,
  TriangleAlert,
  Upload,
  Volume2,
  VolumeX,
  X,
  type LucideIcon,
} from "lucide-react";
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import {
  names,
  icons,
  events as fallbackEvents,
  fleet as fallbackFleet,
  clock,
  positions,
  cyan,
  green,
  red,
  yellow,
  purple,
  blue,
  risks,
  shades,
  fog,
} from "./data";
import {
  fogGuardApi,
  mapBackendHazardToUiEvent,
  mapBackendVehicleToUiFleet,
  WS_BASE_URL,
  type BackendHazard,
  type BackendTrustNetwork,
  type BackendVehicle,
  type BackendVisibility,
  type FogAnalysisResult,
  type FrameAnalysisResponse,
  type UiFleetVehicle,
  type UiHazardEvent,
  type VideoProcessingResponse,
  type VisibilityAnalyzeResponse,
} from "./services/api";

type DetectionMode = "idle" | "camera" | "video" | "simulation";
const detectionModeLabel: Record<DetectionMode, string> = {
  idle: "Idle",
  camera: "Live Camera",
  video: "Uploaded Video",
  simulation: "Simulation",
};

type Action = (i: number) => void;
const routes = [
  "/", "/live-detection", "/hazard-map", "/hazard-trust-network", "/connected-vehicles",
  "/collision-risk", "/fog-analytics", "/alerts", "/settings",
];
const readPage = () => Math.max(0, routes.indexOf(window.location.hash.slice(1)));
const routeHref = (i: number) => `#${routes[i]}`;
function Badge({
  text,
  color = green,
  dot = true,
}: {
  text: string;
  color?: string;
  dot?: boolean;
}) {
  return (
    <span className="badge" style={{ color, background: color + "14", borderColor: color + "30" }}>
      {dot && <i />}
      {text}
    </span>
  );
}
function SymbolBox({ icon: Icon, color = cyan }: { icon: LucideIcon; color?: string }) {
  return (
    <span className="symbol" style={{ color, background: color + "18" }}>
      <Icon size={21} />
    </span>
  );
}
function Card({
  icon: Icon,
  title,
  action,
  children,
  cls = "",
}: {
  icon: LucideIcon;
  title: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  cls?: string;
}) {
  return (
    <section className={"card " + cls}>
      <header>
        <Icon size={19} color={cyan} />
        <h2>{title}</h2>
        {action}
      </header>
      {children}
    </section>
  );
}
function Tabs({ items, value, set }: { items: string[]; value: string; set: (v: string) => void }) {
  return (
    <div className="tabs">
      {items.map((v) => (
        <button key={v} className={value === v ? "selected" : ""} aria-pressed={value === v} onClick={() => set(v)}>
          {v}
        </button>
      ))}
    </div>
  );
}
function Rows({ data }: { data: Record<string, React.ReactNode> }) {
  return (
    <div className="rows">
      {Object.entries(data).map(([k, v]) => (
        <div key={k}>
          <span>{k}</span>
          <strong>{v}</strong>
        </div>
      ))}
    </div>
  );
}
function Chart({
  values,
  color = cyan,
  labels,
  bar = false,
}: {
  values: number[];
  color?: string;
  labels?: string[];
  bar?: boolean;
}) {
  const id = "c" + color.slice(1);
  const Graph = bar ? BarChart : AreaChart;
  return (
    <div style={{ height: labels ? 225 : 46, width: "100%" }}>
      <ResponsiveContainer minWidth={1}>
        <Graph
          data={values.map((value, i) => ({ value, label: labels?.[i] }))}
          margin={{ top: 4, right: 1, bottom: 0, left: 1 }}
        >
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={color} stopOpacity=".32" />
              <stop offset="1" stopColor={color} stopOpacity="0" />
            </linearGradient>
          </defs>
          {labels && <CartesianGrid vertical={false} stroke="#24344b" />}
          {labels && <XAxis dataKey="label" fontSize={11} stroke="#8fa3bc" />}
          {labels && <YAxis width={35} fontSize={11} stroke="#8fa3bc" />}
          {labels && (
            <Tooltip
              contentStyle={{ background: "#101b2b", borderColor: "#304158" }}
              cursor={false}
            />
          )}
          {bar ? (
            <Bar dataKey="value" fill={color} radius={[5, 5, 0, 0]} />
          ) : (
            <Area
              type="monotone"
              dataKey="value"
              isAnimationActive={false}
              stroke={color}
              strokeWidth={2}
              fill={`url(#${id})`}
            />
          )}
        </Graph>
      </ResponsiveContainer>
    </div>
  );
}
function Metrics({
  go,
  hazardsList,
  fleetList,
}: {
  go: Action;
  hazardsList: UiHazardEvent[];
  fleetList: UiFleetVehicle[];
}) {
  const activeVehicles = fleetList.filter((v) => v.online).length;
  const activeHazards = hazardsList.filter((h) => h.status !== "Expired" && h.status !== "Rejected").length;
  const highRiskZones = hazardsList.filter((h) => h.risk >= 2 && h.status !== "Expired" && h.status !== "Rejected").length;
  const verifiedReports = hazardsList.filter((h) => h.status === "Corroborated" || h.status === "Verified").length;
  const counts = [activeVehicles, activeHazards, highRiskZones, verifiedReports].map((n) =>
    String(n).padStart(2, "0"),
  );
  return (
    <div className="metrics">
      {["Active Vehicles", "Active Hazards", "High-Risk Zones", "Verified Hazard Reports"].map(
        (label, i) => {
          const color = [cyan, yellow, red, green][i];
          return (
            <button key={label} className="card metric" onClick={() => go([4, 2, 6, 3][i])}>
              <div className="flex items-center gap-3">
                <SymbolBox color={color} icon={[CarFront, TriangleAlert, MapPin, ShieldCheck][i]} />
                {label}
              </div>
              <div className="flex items-end justify-between">
                <b>{counts[i]}</b>
                <div className="spark">
                  <Chart
                    color={color}
                    values={
                      [
                        [4, 7, 6, 11, 9, 10, 16, 12, 13, 17, 15, 21],
                        [4, 6, 4, 9, 7, 13, 6, 8, 5, 11, 8, 14],
                        [2, 4, 3, 5, 4, 12, 5, 6, 4, 9, 6, 10],
                        [3, 6, 5, 9, 7, 11, 10, 15, 12, 17, 16, 22],
                      ][i]
                    }
                  />
                </div>
              </div>
            </button>
          );
        },
      )}
    </div>
  );
}
function Visibility({
  visibilityData,
  visibilityAnalysis,
}: {
  visibilityData: BackendVisibility | null;
  visibilityAnalysis: VisibilityAnalyzeResponse | null;
}) {
  const hasReal = Boolean(visibilityAnalysis?.has_analyzed_media);
  const meters = visibilityData?.current_visibility_meters ?? 85;
  const density = hasReal
    ? visibilityAnalysis!.fog_severity
    : visibilityData?.fog_density ?? "Dense Fog";
  const risk = hasReal
    ? visibilityAnalysis!.fog_score >= 68
      ? "High Risk"
      : visibilityAnalysis!.fog_score >= 48
        ? "Moderate Risk"
        : "Low Risk"
    : visibilityData?.road_risk ?? "High Risk";
  const riskColor = risk === "High Risk" ? red : risk === "Moderate Risk" ? yellow : green;
  return (
    <Card
      title="Current Visibility"
      icon={Eye}
      cls="visibility"
      action={<CloudFog size={22} color="#98aec8" />}
    >
      <div className="gauge">
        <svg viewBox="0 0 260 146">
          <path
            d="M18 128 A112 112 0 0 1 242 128"
            stroke="#ffffff18"
            strokeWidth="11"
            fill="none"
          />
          {[green, "#86da65", "#ffda47", yellow, "#ff8440", red].map((c, i) => (
            <path
              key={c}
              d="M18 128 A112 112 0 0 1 30.6 76.55"
              transform={`rotate(${i * 30 + 1.3} 130 128)`}
              stroke={c}
              strokeWidth="10"
              strokeLinecap="round"
              fill="none"
            />
          ))}
          {Array.from({ length: 41 }, (_, i) => (
            <path
              key={i}
              d={`M31 128h${i % 5 ? 4 : 8}`}
              stroke="#b7cde3"
              opacity=".65"
              transform={`rotate(${i * 4.5} 130 128)`}
            />
          ))}
          <circle cx="217" cy="57.5" r="8" stroke="white" strokeWidth="3" fill="#ff9240" />
        </svg>
        <div>
          {hasReal ? (
            <>
              <b>{visibilityAnalysis!.visibility_index}</b>%<p>{density}</p>
            </>
          ) : (
            <>
              <b>{meters}</b> m<p>{density}</p>
            </>
          )}
        </div>
      </div>
      <footer>
        <span>
          {hasReal ? "Image-based estimate (OpenCV)" : "Road Risk · Simulated"}
        </span>
        <Badge color={riskColor} text={risk} />
      </footer>
    </Card>
  );
}
const filters = [
  "All hazards",
  "Animals",
  "Vehicles",
  "Pedestrians",
  "Fog zones",
  "Corroborated",
  "Pending",
];
function MapPanel({
  full = false,
  go,
  hazard,
  vehicle,
  layers,
  moving,
  hazardsList,
  fleetList,
}: {
  full?: boolean;
  go: Action;
  hazard: Action;
  vehicle: Action;
  layers: boolean;
  moving: boolean;
  hazardsList: UiHazardEvent[];
  fleetList: UiFleetVehicle[];
}) {
  const [zoom, z] = useState(1),
    [offset, move] = useState([0, 0]),
    [filter, set] = useState(filters[0]),
    [cars, toggle] = useState(layers),
    [menu, open] = useState(false);
  const drag = useRef<number[]>([]);
  const visible = (i: number) => {
    const item = hazardsList[i];
    if (!item) return false;
    const idx = filters.indexOf(filter);
    if (idx === 0) return true;
    const lower = item.name.toLowerCase();
    if (idx === 1) return lower.includes("animal") || lower.includes("deer") || lower.includes("dog") || lower.includes("bird");
    if (idx === 2) return lower.includes("vehicle") || lower.includes("stopped") || lower.includes("car") || lower.includes("truck") || lower.includes("bus");
    if (idx === 3) return lower.includes("pedestrian") || lower.includes("person");
    if (idx === 4) return lower.includes("fog");
    if (idx === 5) return item.status === "Corroborated" || item.status === "Verified";
    if (idx === 6) return ["Pending", "Unverified", "Under verification"].includes(item.status);
    return true;
  };
  return (
    <Card
      cls={"map " + (full ? "full" : "")}
      icon={MapIcon}
      title={full ? "Portland, Oregon" : "Live Road Monitoring"}
      action={
        <>
          <Badge text={moving ? (full ? "Simulated" : "Live") : "Paused"} color={moving ? green : yellow} />
          {!full && (
            <button aria-label="Expand map" onClick={() => go(2)}>
              <Maximize size={17} />
            </button>
          )}
        </>
      }
    >
      {full && <Tabs items={filters} value={filter} set={set} />}
      <div
        className="maparea"
        onPointerDown={(e) => {
          if ((e.target as HTMLElement).closest("button")) return;
          drag.current = [e.clientX - offset[0], e.clientY - offset[1]];
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          if (e.currentTarget.hasPointerCapture(e.pointerId)) {
            const { clientWidth: w, clientHeight: h } = e.currentTarget;
            move(
              [w, h].map((n, i) => {
                const max = ((zoom - 1) * n) / 2;
                return Math.max(-max, Math.min(max, [e.clientX, e.clientY][i] - drag.current[i]));
              }),
            );
          }
        }}
      >
        <div
          className="terrain"
          style={{ transform: `translate(${offset[0]}px,${offset[1]}px) scale(${zoom})` }}
        >
          {[
            "Northwest",
            "Pearl District",
            "Portland",
            "Lloyd District",
            "Kerns",
            "Buckman",
            "Goose Hollow",
            "Hosford",
            "405",
            "84",
            "5",
            "26",
          ].map((t, i) => (
            <span
              key={t}
              className={i > 7 ? "interstate" : "town"}
              style={{
                left: [16, 37, 40, 64, 86, 69, 22, 78, 28, 78, 52, 9][i] + "%",
                top: [21, 29, 60, 29, 32, 59, 74, 84, 16, 47, 66, 60][i] + "%",
                fontSize: (i === 2 ? 17 : i > 7 ? 9 : 11) / zoom,
              }}
            >
              {t}
            </span>
          ))}
          {visible(2) && (
            <>
              <div className="fogzone" />
              <div className="fogzone second" />
            </>
          )}
          {visible(4) && (
            <svg className="roadline" viewBox="0 0 1000 500" preserveAspectRatio="none">
              <path
                d="M81 307 Q125 300 173 322 T280 343"
                stroke={red}
                strokeWidth="4"
                fill="none"
              />
            </svg>
          )}
          {cars &&
            positions.map(([x, y, a], i) => {
              const v = fleetList[i];
              const vx = v?.mapX ?? x;
              const vy = v?.mapY ?? y;
              const va = v?.headingDeg ?? a;
              return (
                <button
                  key={v?.id ?? i}
                  className="pin car"
                  style={{
                    animationPlayState: moving ? "running" : "paused",
                    animationDelay: `-${i * 2}s`,
                    left: vx + "%",
                    top: vy + "%",
                    transform: `translate(-50%,-50%) scale(${1 / zoom}) rotate(${va - 45}deg)`,
                  }}
                  title={v?.id ?? `FG-${101 + i}`}
                  onClick={() => vehicle(i)}
                >
                  <Navigation fill="white" size={14} />
                </button>
              );
            })}
          {hazardsList.map(
            ({ id, x, y, color, icon: Icon, name, status }, i) =>
              visible(i) &&
              x !== null &&
              y !== null &&
              status !== "Expired" &&
              status !== "Rejected" &&
              (full || i < 4 || i >= 8) && (
                <button
                  key={id}
                  className="pin danger"
                  title={`${name} (${status})`}
                  style={{
                    left: x + "%",
                    top: y + "%",
                    background: color,
                    boxShadow: `0 0 0 6px ${color}32,0 0 18px ${color}77`,
                    transform: `translate(-50%,-50%) scale(${1 / zoom})`,
                  }}
                  onClick={() => hazard(i)}
                >
                  <Icon size={18} strokeWidth={2.6} />
                </button>
              ),
          )}
        </div>
        <div className="tools">
          <button title="Map layers" onClick={() => open(!menu)}>
            <Layers />
          </button>
          {menu && (
            <button className="layer" onClick={() => toggle(!cars)}>
              {cars && <Check />}Vehicles
            </button>
          )}
          <button title="Zoom in" onClick={() => z(Math.min(3, zoom + 0.5))}>
            <Plus />
          </button>
          <button
            title="Zoom out"
            onClick={() => {
              z(Math.max(1, zoom - 0.5));
              move([0, 0]);
            }}
          >
            <Minus />
          </button>
          <button
            title="Recenter"
            onClick={() => {
              z(1);
              move([0, 0]);
            }}
          >
            <Focus />
          </button>
        </div>
      </div>
      <div className="legend">
        {["Vehicles", "Animal", "Stopped vehicle", "Fog zone", "Critical hazard"].map((s, i) => {
          const Icon = [Navigation, fallbackEvents[0].icon, CarFront, CloudFog, TriangleAlert][i];
          return (
            <span key={s}>
              <Icon size={15} color={[cyan, yellow, red, purple, red][i]} />
              {s}
            </span>
          );
        })}
      </div>
      {full && (
        <details className="border-t border-[var(--line)]">
          <summary className="min-h-11 cursor-pointer px-5 py-3 text-sm">
            Browse {hazardsList.filter((h, i) => h.status !== "Expired" && visible(i)).length} hazards
          </summary>
          {hazardsList.map((e, i) => e.status !== "Expired" && visible(i) && (
            <button key={e.id} className="line" onClick={() => hazard(i)}>
              <e.icon size={18} color={e.color} />
              <span>
                {e.name} · {e.status}
                <small>
                  {e.locationStatus === "missing" ? "Location missing (unmapped)" : e.location} ·{" "}
                  {e.sourceType === "real_ai_detection" ? "AI Detection" : "Simulated"}
                </small>
              </span>
              <ChevronRight className="ml-auto" />
            </button>
          ))}
        </details>
      )}
    </Card>
  );
}
const stages = [
  "Vehicle A detected a possible deer",
  "Hazard report received",
  "Location and timestamp validated",
  "Sensor evidence and confidence evaluated",
  "Vehicle B independently confirmed the deer",
  "Trust score updated to 92/100",
  "Verified warning delivered to Vehicle C",
  "Report expired after 15 minutes",
];
const statuses = [
  "Unverified",
  "Under verification",
  "Under verification",
  "Under verification",
  "Corroborated",
  "Verified",
  "Verified",
  "Expired",
];
function statusColor(status: string) {
  if (status === "Corroborated" || status === "Verified") return green;
  if (status === "Rejected") return red;
  if (status === "Expired") return blue;
  return yellow;
}
function Nodes({
  step = 6,
  detailed = false,
  reporterId = "FG-101",
  witnessId = "FG-105",
  approachingId = "FG-109",
  sourceLabel = "Simulated",
}: {
  step?: number;
  detailed?: boolean;
  reporterId?: string;
  witnessId?: string;
  approachingId?: string;
  sourceLabel?: string;
}) {
  return (
    <div className="nodes">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none">
        <path
          d="M15 24 H26 Q31 24 33 35 T42 50 H85 M15 76 H26 Q31 76 33 65 T42 50"
          stroke={detailed ? "#38627e" : cyan}
          fill="none"
          vectorEffect="non-scaling-stroke"
          strokeDasharray="5 4"
        />
        {detailed && [
          "M15 24 H26 Q31 24 33 35 T42 50 H50",
          "M15 76 H26 Q31 76 33 65 T42 50 H50",
          "M50 50 H85",
        ].map((d, i) => (
          <path key={d} d={d} stroke={i === 2 ? green : cyan} fill="none"
            vectorEffect="non-scaling-stroke" strokeWidth="2"
            strokeDasharray={step === 7 ? "4 6" : undefined}
            opacity={step >= [1, 4, 6][i] ? (step === 7 ? .45 : 1) : 0}
          />
        ))}
      </svg>
      {["Vehicle A", "Vehicle B", "Trust Engine", "Vehicle C"].map((n, i) => {
        const Icon = i === 2 ? ShieldCheck : CarFront;
        return (
          <div
            key={n}
            style={{
              left: [15, 15, 50, 85][i] + "%",
              top: [24, 76, 50, 50][i] + "%",
              opacity: step < [0, 4, 1, 6][i] ? 0.35 : 1,
            }}
          >
            <Icon />
            <label>
              {n}
              <small>{detailed
                ? [
                    `${reporterId} · ${sourceLabel}`,
                    `${witnessId || "Awaiting"} · Witness`,
                    "Evaluates reports",
                    `${approachingId || "Standby"} · Approaching`,
                  ][i]
                : ["Detected", "Corroborated", "Verification", "Warned"][i]}</small>
            </label>
          </div>
        );
      })}
    </div>
  );
}
const trustPhases = [
  { label: "Detect", step: 0, detail: "Vehicle A detects a road hazard. A single report starts as Pending until corroborated." },
  { label: "Validate", step: 2, detail: "The trust engine checks report freshness, source vehicle identity, and location consistency." },
  { label: "Corroborate", step: 4, detail: "An independent vehicle reports the same hazard on the corridor, raising trust score and status." },
  { label: "Warn", step: 6, detail: "Approaching vehicles receive a hazard_warning broadcast once corroborated above threshold." },
  { label: "Expire", step: 7, detail: "Stale reports expire after 15 minutes (900s) without fresh confirmation." },
];
function Trust({
  now,
  vehicle,
  hazardsList,
  fleetList,
  trustNetwork,
  backendConnected,
  selectedHazardId,
  onSelectHazardId,
  onRefreshBackend,
}: {
  now: number;
  vehicle: Action;
  hazardsList: UiHazardEvent[];
  fleetList: UiFleetVehicle[];
  trustNetwork: BackendTrustNetwork | null;
  backendConnected: boolean;
  selectedHazardId: string;
  onSelectHazardId: (id: string) => void;
  onRefreshBackend: (hazardId?: string) => void;
}) {
  const [step, set] = useState(6),
    [play, run] = useState(false),
    [busyAction, setBusyAction] = useState(""),
    [actionNote, setActionNote] = useState("");
  useEffect(() => {
    if (play) {
      const timer = setTimeout(() => {
        if (step === 7) run(false);
        else set(step + 1);
      }, 1800);
      return () => clearTimeout(timer);
    }
  }, [step, play]);

  const activeHazard =
    hazardsList.find((h) => h.id === (selectedHazardId || trustNetwork?.featured_hazard_id)) ??
    hazardsList[0] ??
    fallbackEvents[0];

  // Sync visual stage step when inspecting a real backend hazard while not replaying
  const backendStatus = trustNetwork?.evaluation.status ?? activeHazard.status;
  const effectiveStep = play
    ? step
    : backendConnected && trustNetwork
      ? backendStatus === "Expired"
        ? 7
        : backendStatus === "Corroborated"
          ? 6
          : 2
      : step;

  const liveScore = trustNetwork?.evaluation.score ?? activeHazard.trust;
  const score =
    !play && backendConnected
      ? liveScore
      : [0, 25, 42, 60, 84, 92, 92, 0][effectiveStep];
  const phase = trustPhases.filter((p) => p.step <= effectiveStep).at(-1)!;
  const select = (i: number) => { run(false); set(i); };
  const factorByKey = (key: string) =>
    trustNetwork?.evaluation.factors.find((f) => f.key === key)?.score;
  const bars = [
    {
      label: "Detection confidence",
      threshold: 3,
      val: factorByKey("detection_confidence") ?? activeHazard.confidence,
    },
    {
      label: "Report freshness",
      threshold: 2,
      val: factorByKey("freshness") ?? 95,
    },
    {
      label: "Location consistency",
      threshold: 2,
      val: factorByKey("location_consistency") ?? 92,
    },
    {
      label: "Independent corroboration",
      threshold: 4,
      val: factorByKey("corroboration") ?? 90,
    },
    {
      label: "Source vehicle identity",
      threshold: 3,
      val: factorByKey("vehicle_identity") ?? 85,
    },
    {
      label: "Duplicate & conflict integrity",
      threshold: 3,
      val: factorByKey("duplicate_conflict") ?? 100,
    },
  ];

  const runCollabAction = async (
    label: string,
    fn: () => Promise<void>,
  ) => {
    setBusyAction(label);
    setActionNote("");
    try {
      await fn();
      onRefreshBackend(activeHazard.id);
    } catch (err) {
      setActionNote(err instanceof Error ? err.message : "Action failed");
    } finally {
      setBusyAction("");
    }
  };

  const timelineItems = trustNetwork?.timeline ?? activeHazard.timeline ?? [];
  const witnessId = trustNetwork?.corroborating_vehicle ?? activeHazard.corroboratingVehicles?.[0];
  const sourceLabel =
    (trustNetwork?.source_type ?? activeHazard.sourceType) === "real_ai_detection"
      ? "AI Detection"
      : "Simulated";

  return (
    <>
      {backendConnected && (
        <Card
          title="Active Hazard Under Evaluation"
          icon={ShieldCheck}
          action={
            <div className="flex flex-wrap gap-2">
              <Badge text={`${trustNetwork?.corroborated_hazards_count ?? 0} Corroborated`} color={green} />
              <Badge text={`${trustNetwork?.pending_hazards_count ?? 0} Pending`} color={yellow} />
              <Badge text={`${trustNetwork?.rejected_hazards_count ?? 0} Rejected`} color={red} />
              <Badge text={`${trustNetwork?.expired_hazards_count ?? 0} Expired`} color={blue} />
            </div>
          }
        >
          <div className="inset flex flex-wrap items-center gap-3">
            <select
              aria-label="Select hazard to inspect"
              className="!m-0 !w-auto min-w-[260px]"
              value={activeHazard.id}
              onChange={(ev) => {
                onSelectHazardId(ev.target.value);
                onRefreshBackend(ev.target.value);
              }}
            >
              {hazardsList.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.id} · {h.name} ({h.status} · {h.trust}/100)
                </option>
              ))}
            </select>
            <button
              className="rounded-lg border border-[#2a4a66] bg-[#13253a] px-3 py-2 text-xs text-white disabled:opacity-40"
              disabled={Boolean(busyAction) || activeHazard.status === "Expired"}
              onClick={() =>
                void runCollabAction("corroborate", async () => {
                  const witness = activeHazard.vehicle === "FG-105" ? "FG-106" : "FG-105";
                  await fogGuardApi.corroborateHazard(activeHazard.id, {
                    vehicle_id: witness,
                    confidence: 91,
                    action: "corroborate",
                    notes: "Independent witness confirmation (simulated vehicle identity)",
                    is_simulated: true,
                  });
                  setActionNote(`Witness ${witness} corroborated ${activeHazard.id}.`);
                })
              }
            >
              {busyAction === "corroborate" ? "Corroborating..." : "Corroborate (FG-105)"}
            </button>
            <button
              className="rounded-lg border border-[#5a3240] bg-[#2a1520] px-3 py-2 text-xs text-[#ff9ca6] disabled:opacity-40"
              disabled={Boolean(busyAction) || activeHazard.status === "Expired"}
              onClick={() =>
                void runCollabAction("conflict", async () => {
                  await fogGuardApi.corroborateHazard(activeHazard.id, {
                    vehicle_id: "FG-112",
                    confidence: 88,
                    action: "conflict",
                    category: "All clear",
                    notes: "Conflicting observation submitted via Trust Network view",
                    is_simulated: true,
                  });
                  setActionNote(`Conflicting report from FG-112 recorded on ${activeHazard.id}.`);
                })
              }
            >
              {busyAction === "conflict" ? "Submitting..." : "Report Conflict (FG-112)"}
            </button>
            <button
              className="rounded-lg border border-[#2c3f58] bg-[#122033] px-3 py-2 text-xs text-[#b8cae0] disabled:opacity-40"
              disabled={Boolean(busyAction) || activeHazard.status === "Expired"}
              onClick={() =>
                void runCollabAction("expire", async () => {
                  await fogGuardApi.expireStaleHazards({
                    hazard_id: activeHazard.id,
                    force_expire: true,
                  });
                  setActionNote(`${activeHazard.id} marked Expired.`);
                })
              }
            >
              {busyAction === "expire" ? "Expiring..." : "Expire Hazard"}
            </button>
          </div>
          {actionNote && <p className="inset pt-0 text-xs text-[var(--cyan)]">{actionNote}</p>}
        </Card>
      )}
      <div className="pair">
        <Card
          cls="border-[#29516a]"
          title="Vehicle-to-vehicle verification"
          icon={Network}
          action={
            <button
              className="link min-h-11"
              onClick={() => {
                if (step >= 6 && !play) set(0);
                run(!play);
              }}
            >
              {play ? <Pause /> : <Play />}
              {play ? "Pause" : "Replay"}
            </button>
          }
        >
          <div className="inset flex flex-wrap items-center gap-3 border-y border-[var(--line)] bg-[#0d192a]">
            <SymbolBox icon={activeHazard.icon} color={activeHazard.color} />
            <div>
              {trustNetwork?.featured_category ?? activeHazard.name} ·{" "}
              {trustNetwork?.featured_hazard_id ?? activeHazard.id}
              <small>
                {trustNetwork?.featured_location ?? activeHazard.location} ·{" "}
                {sourceLabel} · Location: {trustNetwork?.location_status ?? activeHazard.locationStatus ?? "simulated"}
              </small>
            </div>
            <Badge
              text={play ? statuses[step] : backendConnected ? backendStatus : statuses[step]}
              color={play ? statusColor(statuses[step]) : statusColor(backendStatus)}
            />
          </div>
          <Nodes
            step={effectiveStep}
            detailed
            reporterId={trustNetwork?.reporting_vehicle ?? activeHazard.vehicle}
            witnessId={witnessId ?? undefined}
            approachingId={trustNetwork?.approaching_vehicle ?? undefined}
            sourceLabel={sourceLabel}
          />
          <div className="flex flex-wrap items-center gap-x-4 border-t border-[var(--line)] px-4 py-1 text-xs text-[var(--muted)]">
            <span>Reporter: <strong className="text-white">{trustNetwork?.reporting_vehicle ?? activeHazard.vehicle}</strong></span>
            <span>
              Corroborating:{" "}
              <strong className="text-white">
                {trustNetwork?.corroborating_vehicles?.length
                  ? trustNetwork.corroborating_vehicles.join(", ")
                  : "None yet"}
              </strong>
            </span>
            {(trustNetwork?.conflicting_vehicles?.length ?? 0) > 0 && (
              <span className="text-[#ff8592]">
                Conflicts: {trustNetwork!.conflicting_vehicles.join(", ")}
              </span>
            )}
            <button
              className="link ml-auto min-h-11"
              onClick={() =>
                vehicle(
                  Math.max(
                    0,
                    fleetList.findIndex(
                      (f) => f.id === (trustNetwork?.reporting_vehicle ?? activeHazard.vehicle),
                    ),
                  ),
                )
              }
            >
              Inspect {trustNetwork?.reporting_vehicle ?? activeHazard.vehicle} <ArrowUpRight size={14} />
            </button>
          </div>
        </Card>
        <Card title="Hazard Trust Score" icon={ShieldCheck}>
          <div className="center">
            <b className="score">
              {score}
              <span>/100</span>
            </b>
            <p>{play ? statuses[step] : backendStatus}</p>
            <small>
              {backendConnected
                ? "Rule-based heuristic score · Not a calibrated probability"
                : "Demo score · Not a validated probability"}
            </small>
          </div>
          {bars.map((b) => (
            <div className="bar" key={b.label}>
              <span className="flex justify-between gap-2 text-sm">
                {b.label}
                <strong className="text-[var(--cyan)]">
                  {effectiveStep === 7 || effectiveStep < b.threshold ? "—" : `${b.val}/100`}
                </strong>
              </span>
              <div aria-hidden="true">
                <i
                  style={{
                    width: (effectiveStep === 7 || effectiveStep < b.threshold ? 0 : b.val) + "%",
                  }}
                />
              </div>
            </div>
          ))}
        </Card>
      </div>
      <Card title="Verification workflow" icon={Activity}>
        <Tabs items={trustPhases.map((p) => p.label)} value={phase.label}
          set={(label) => select(trustPhases.find((p) => p.label === label)!.step)} />
        <div className="mx-4 mb-4 rounded-lg border border-[#26415a] bg-[#0b182a] p-4" aria-live="polite">
          <span className="text-xs font-semibold uppercase tracking-wider text-[var(--cyan)]">
            {backendConnected && !play ? `Live Evaluation · ${backendStatus}` : `Step ${effectiveStep + 1} of ${stages.length}`}
          </span>
          <h3 className="mt-1 text-base font-semibold">
            {backendConnected && !play
              ? `${activeHazard.id} · ${activeHazard.name} (${score}/100)`
              : stages[effectiveStep]}
          </h3>
          <p className="mt-1 text-sm text-[var(--muted)]">
            {backendConnected && !play && trustNetwork
              ? trustNetwork.evaluation.explanation
              : phase.detail}
          </p>
        </div>
      </Card>
      <Timeline
        step={effectiveStep}
        now={now}
        choose={select}
        auditItems={backendConnected && timelineItems.length > 0 ? timelineItems : undefined}
      />
    </>
  );
}
function Timeline({
  step,
  now,
  choose,
  auditItems,
}: {
  step: number;
  now: number;
  choose?: Action;
  auditItems?: { id: number; event_type: string; summary: string; status_after: string; trust_score: number; created_at: string }[];
}) {
  return (
    <Card title={choose ? "Event Timeline" : "Live System Activity"} icon={Activity}>
      {auditItems
        ? auditItems.map((ev) => (
            <div key={ev.id} className="line">
              <CircleCheck
                size={17}
                color={
                  ev.status_after === "Expired"
                    ? blue
                    : ev.status_after === "Rejected"
                      ? red
                      : ev.status_after === "Corroborated"
                        ? green
                        : yellow
                }
              />
              <span>
                {ev.summary}
                <small>{ev.event_type} · Trust {ev.trust_score}/100 · {ev.status_after}</small>
              </span>
              <small>{clock(Date.parse(ev.created_at) || now)}</small>
            </div>
          ))
        : stages.map(
            (s, i) =>
              (choose || [0, 1, 3, 6].includes(i)) && (
                <button
                  key={i}
                  disabled={!choose}
                  onClick={() => choose?.(i)}
                  aria-current={choose && i === step ? "step" : undefined}
                  className={"line " + (choose && i === step ? "current" : "")}
                >
                  <CircleCheck size={17} color={i <= step ? green : "#506179"} />
                  {s}
                  <small>{clock(now - 12000 + (i === 7 ? 900000 : i * 1400))}</small>
                </button>
              ),
          )}
    </Card>
  );
}
function Events({
  now,
  select,
  go,
  alerts = false,
  reviewed = [],
  hazardsList,
}: {
  now: number;
  select: Action;
  go: Action;
  alerts?: boolean;
  reviewed?: string[];
  hazardsList: UiHazardEvent[];
}) {
  const [q, search] = useState(""),
    [tab, set] = useState("All"),
    [pending, setPending] = useState(false);
  const list = hazardsList.filter(
    (e) =>
      [e.name, e.location, e.vehicle, e.status].join(" ").toLowerCase().includes(q.toLowerCase()) &&
      (tab === "All" || risks[e.risk] === tab) &&
      (!pending || !reviewed.includes(e.id)),
  );
  return (
    <Card
      icon={alerts ? Bell : History}
      title={alerts ? "Notification Center" : "Recent Hazard Events"}
      action={
        !alerts && (
          <button className="link" onClick={() => go(7)}>
            View all <ArrowRight />
          </button>
        )
      }
    >
      {alerts && (
        <>
          <input
            aria-label="Search alerts"
            placeholder="Search alerts, locations or vehicles"
            value={q}
            onChange={(e) => search(e.target.value)}
          />
          <Tabs value={tab} set={set} items={["All", ...risks]} />
          <div className="flex flex-wrap items-center justify-between gap-2 px-5 pb-4">
            <span className="text-sm text-[var(--muted)]">{list.length} matching · {hazardsList.length - reviewed.length} unreviewed</span>
            <label className="inline-flex min-h-11 cursor-pointer items-center gap-2">
              <input type="checkbox" className="!w-4 !p-0 accent-cyan-400" checked={pending} onChange={(e) => setPending(e.target.checked)} />
              Unreviewed only
            </label>
          </div>
        </>
      )}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Hazard",
                "Location",
                "Time",
                ...(alerts
                  ? ["Severity", "Source", "Trust", "Delivery", "Review"]
                  : ["Confidence", "Status"]),
              ].map((v) => (
                <th key={v}>{v}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {list.slice(0, alerts ? 12 : 5).map((e) => (
              <tr key={e.id} onClick={() => select(hazardsList.indexOf(e))}>
                <td>
                  <button>
                    <e.icon color={e.color} size={17} />
                    {e.name}
                  </button>
                </td>
                <td>{e.location.split(",")[0]}</td>
                <td>{clock(now - e.age * 1000)}</td>
                {alerts ? (
                  <>
                    <td>
                      <Badge color={shades[e.risk]} text={risks[e.risk]} />
                    </td>
                    <td>
                      {e.vehicle}
                      {e.sourceType === "real_ai_detection" ? " · AI" : " · Sim"}
                    </td>
                    <td>{e.trust}/100 ({e.status})</td>
                    <td>
                      {e.status === "Expired"
                        ? "Expired"
                        : e.status === "Rejected"
                          ? "Suppressed"
                          : e.status === "Corroborated" && e.trust >= 70
                            ? "Delivered"
                            : "Pending"}
                    </td>
                    <td>{reviewed.includes(e.id) ? "Reviewed" : "Unreviewed"}</td>
                  </>
                ) : (
                  <>
                    <td>{e.confidence}%</td>
                    <td>
                      <Badge text={e.status} color={statusColor(e.status)} />
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
        {!list.length && <p className="inset">No matching events</p>}
      </div>
    </Card>
  );
}
function Distribution({
  analytics = false,
  percentages = [50, 25, 17, 8],
  centerCount = "24",
}: {
  analytics?: boolean;
  percentages?: number[];
  centerCount?: string;
}) {
  return (
    <Card title={analytics ? "Fog Severity Distribution" : "Risk Distribution"} icon={ChartIcon}>
      <div className="dist">
        <div className="donut">{analytics ? "Fog" : centerCount}</div>
        <div>
          {(analytics ? fog : risks).map((s, i) => (
            <p key={s}>
              <i style={{ background: shades[i] }} />
              {s} <strong>{percentages[i] ?? [50, 25, 17, 8][i]}%</strong>
            </p>
          ))}
        </div>
      </div>
    </Card>
  );
}
const ChartIcon = icons[6];
function Fleet({
  select,
  now,
  fleetList,
}: {
  select: Action;
  now: number;
  fleetList: UiFleetVehicle[];
}) {
  const [q, search] = useState(""),
    [tab, set] = useState("Connected");
  const list = fleetList.filter(
    (v) =>
      (v.location + v.id).toLowerCase().includes(q.toLowerCase()) &&
      (tab === "Offline"
        ? !v.online
        : tab === "Recently notified"
          ? v.notified
          : tab === "Approaching hazards"
            ? v.risk > 1 && v.online
            : v.online),
  );
  return (
    <>
      <input
        placeholder="Search by vehicle ID or location"
        value={q}
        onChange={(e) => search(e.target.value)}
      />
      <Tabs
        value={tab}
        set={set}
        items={["Connected", "Offline", "Approaching hazards", "Recently notified"]}
      />
      <div className="fleet">
        {list.map((v) => (
          <button key={v.id} className="card" onClick={() => select(fleetList.indexOf(v))}>
            <header>
              <CarFront color={cyan} />
              <h2>{v.id}</h2>
              <Badge text={v.online ? "Connected" : "Offline"} color={v.online ? green : red} />
            </header>
            <Rows
              data={{
                Location: v.location,
                Speed: v.speed + " km/h",
                Exposure: fog[v.risk],
                Risk: <span style={{ color: shades[v.risk] }}>{risks[v.risk]}</span>,
                "Last contact": clock(now - v.age * 1000),
              }}
            />
          </button>
        ))}
      </div>
      {!list.length && "No matching vehicles"}
    </>
  );
}
function Scene({ street = false, trajectory = false }: { street?: boolean; trajectory?: boolean }) {
  const src = street ? "/street.webp" : "/road.webp";
  const alt = street
    ? "Simulated foggy city street with a motorcyclist and pedestrian"
    : "Simulated foggy highway with a deer crossing ahead";
  const [imgState, setImgState] = useState<{ src: string; status: "loading" | "loaded" | "error" }>({
    src,
    status: "loading",
  });
  const imgRef = useRef<HTMLImageElement>(null);
  const loaded = imgState.src === src && imgState.status === "loaded";
  const failed = imgState.src === src && imgState.status === "error";

  useEffect(() => {
    const el = imgRef.current;
    if (el && el.complete) {
      setImgState({ src, status: el.naturalWidth > 0 ? "loaded" : "error" });
    } else {
      setImgState({ src, status: "loading" });
    }
  }, [src]);

  return (
    <div className="scene scene-sim">
      <div className="scene-fallback" aria-hidden={loaded}>
        <svg viewBox="0 0 800 450" preserveAspectRatio="xMidYMid slice" className="scene-fallback-svg">
          <defs>
            <linearGradient id={street ? "skyStreet" : "skyRoad"} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#091527" />
              <stop offset="48%" stopColor="#122742" />
              <stop offset="72%" stopColor="#1a3452" />
              <stop offset="100%" stopColor="#0a1626" />
            </linearGradient>
            <radialGradient id="fogGlow" cx="50%" cy="52%" r="48%">
              <stop offset="0%" stopColor="#00d5ff" stopOpacity="0.14" />
              <stop offset="100%" stopColor="#00d5ff" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect width="800" height="450" fill={street ? "url(#skyStreet)" : "url(#skyRoad)"} />
          <rect width="800" height="450" fill="url(#fogGlow)" />
          <polygon points="0,450 325,215 475,215 800,450" fill="#0d1b2e" stroke="#26405c" strokeWidth="1.5" />
          <line x1="400" y1="215" x2="400" y2="450" stroke="#00d5ff" strokeOpacity="0.35" strokeWidth="2.5" strokeDasharray="18 16" />
          <line x1="360" y1="215" x2="180" y2="450" stroke="#476a8c" strokeOpacity="0.35" strokeWidth="1.5" />
          <line x1="440" y1="215" x2="620" y2="450" stroke="#476a8c" strokeOpacity="0.35" strokeWidth="1.5" />
          {street ? (
            <>
              <rect x="45" y="130" width="110" height="150" rx="4" fill="#0c1c30" stroke="#1f354e" />
              <rect x="165" y="160" width="75" height="110" rx="4" fill="#0e2036" stroke="#1f354e" />
              <rect x="570" y="145" width="90" height="130" rx="4" fill="#0e2036" stroke="#1f354e" />
              <rect x="670" y="115" width="100" height="175" rx="4" fill="#0c1c30" stroke="#1f354e" />
            </>
          ) : (
            <>
              <path d="M0 245 Q130 190 250 230 T510 218 T800 240 L800 280 L0 280 Z" fill="#0f2338" opacity="0.65" />
              <ellipse cx="400" cy="235" rx="340" ry="38" fill="#8bb4d6" opacity="0.09" />
              <ellipse cx="400" cy="255" rx="390" ry="28" fill="#a7cce8" opacity="0.07" />
            </>
          )}
        </svg>
        <div className="scene-fallback-badge">
          {failed
            ? "Simulation placeholder · Preview asset unavailable (Git LFS asset not fetched)"
            : "Simulation preview · Illustrative scene"}
        </div>
      </div>
      <img
        ref={imgRef}
        src={src}
        alt={alt}
        className="scene-photo"
        style={{ opacity: loaded ? 1 : 0 }}
        onLoad={() => setImgState({ src, status: "loaded" })}
        onError={() => setImgState({ src, status: "error" })}
      />
      <span className="scene-mode-pill">SIMULATION · DEMO DATA</span>
      {street ? (
        ["Motorcycle", "Pedestrian"].map((s, i) => (
          <div
            className="det-box"
            key={s}
            style={{
              left: i ? "58%" : "34%",
              top: i ? "55%" : "56%",
              height: i ? "18%" : "14%",
              width: "5%",
              color: i ? yellow : cyan,
            }}
          >
            <b style={{ background: i ? yellow : cyan, top: i ? -24 : "100%" }}>
              {s} #{51 + i} · {i ? 97 : 93}% (sim)
            </b>
          </div>
        ))
      ) : (
        <>
          {trajectory && (
            <svg viewBox="0 0 100 56.25" className="roadline" fill="none" strokeWidth="0.5">
              <path d="M60 48Q51 45 40 45H27" stroke={red} strokeDasharray="1 1" />
              <path d="M30 43L27 45L30 47" stroke={red} />
              <path d="M43 56L40 45" stroke={cyan} />
              <circle cx="40" cy="45" r="2" stroke={yellow} />
            </svg>
          )}
          {["Deer", "Car", "Truck"].map((s, i) => (
            <div
              className="det-box"
              key={s}
              style={{
                left: [52, 27, 34][i] + "%",
                top: [50, 55, 48][i] + "%",
                width: [24, 8, 5][i] + "%",
                height: [39, 11, 10][i] + "%",
                color: i ? cyan : red,
              }}
            >
              <b
                style={{
                  background: i ? cyan : red,
                  top: i === 2 ? "auto" : i === 1 ? "100%" : -23,
                  bottom: i === 2 ? "100%" : "auto",
                }}
              >
                {s} #{41 + i} · {[98, 95, 89][i]}% (sim)
              </b>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
const corridorPresets: Record<string, { label: string; mapX?: number; mapY?: number; status: "missing" | "simulated" }> = {
  missing: { label: "Location not provided (keep missing)", status: "missing" },
  "I-84 East, Lloyd District": { label: "I-84 East, Lloyd District (Simulated corridor)", mapX: 65, mapY: 41, status: "simulated" },
  "I-405 North, Pearl District": { label: "I-405 North, Pearl District (Simulated corridor)", mapX: 28, mapY: 35, status: "simulated" },
  "I-5 South, South Waterfront": { label: "I-5 South, South Waterfront (Simulated corridor)", mapX: 55, mapY: 75, status: "simulated" },
};
function detectionCategoryColor(category: string): string {
  if (category === "animal") return red;
  if (category === "pedestrian") return yellow;
  return cyan;
}
function fogBadgeColor(severity?: string): string {
  if (severity === "Dense Fog") return red;
  if (severity === "Moderate Fog") return yellow;
  if (severity === "Light Fog") return blue;
  return green;
}
type CameraState = "idle" | "starting" | "active" | "error" | "insecure" | "unsupported";
function Detection({
  voice,
  toggle,
  backendConnected,
  assignedVehicle,
  mode,
  onModeChange,
  onAnalyzed,
  onLiveFogAnalyzed,
  onInspectHazard,
}: {
  voice: boolean;
  toggle: (message?: string) => void;
  backendConnected: boolean;
  assignedVehicle: string;
  mode: DetectionMode;
  onModeChange: (nextMode: DetectionMode) => void;
  onAnalyzed: (createdHazardId?: string) => void;
  onLiveFogAnalyzed: (fogResult: FogAnalysisResult, sourceLabel: string) => void;
  onInspectHazard: (hazardId: string) => void;
}) {
  const [simRunning, setSimRunning] = useState(true),
    [time, tick] = useState(Date.now()),
    [url, upload] = useState(""),
    [angle, change] = useState("Highway"),
    [processing, setProcessing] = useState(false),
    [uploadError, setUploadError] = useState(""),
    [videoResult, setVideoResult] = useState<VideoProcessingResponse | null>(null),
    [viewMode, setViewMode] = useState("Annotated frames"),
    [frameIdx, setFrameIdx] = useState(0),
    [corridor, setCorridor] = useState("missing"),
    [cameraState, setCameraState] = useState<CameraState>("idle"),
    [cameraError, setCameraError] = useState(""),
    [liveResult, setLiveResult] = useState<FrameAnalysisResponse | null>(null),
    [liveInferenceError, setLiveInferenceError] = useState(""),
    [liveFramesAnalyzed, setLiveFramesAnalyzed] = useState(0),
    [emitCameraHazards, setEmitCameraHazards] = useState(false),
    [lastFrameAt, setLastFrameAt] = useState<number | null>(null);

  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const captureCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const loopIdRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const timerRef = useRef<number | undefined>(undefined);
  const firstFrameRef = useRef(true);
  const backendConnectedRef = useRef(backendConnected);
  const emitHazardsRef = useRef(emitCameraHazards);
  const corridorRef = useRef(corridor);
  const assignedVehicleRef = useRef(assignedVehicle);
  const onAnalyzedRef = useRef(onAnalyzed);
  const onLiveFogRef = useRef(onLiveFogAnalyzed);

  useEffect(() => {
    backendConnectedRef.current = backendConnected;
  }, [backendConnected]);
  useEffect(() => {
    emitHazardsRef.current = emitCameraHazards;
  }, [emitCameraHazards]);
  useEffect(() => {
    corridorRef.current = corridor;
  }, [corridor]);
  useEffect(() => {
    assignedVehicleRef.current = assignedVehicle;
  }, [assignedVehicle]);
  useEffect(() => {
    onAnalyzedRef.current = onAnalyzed;
  }, [onAnalyzed]);
  useEffect(() => {
    onLiveFogRef.current = onLiveFogAnalyzed;
  }, [onLiveFogAnalyzed]);

  const street = angle === "City street";
  const isSecure = typeof window !== "undefined" ? window.isSecureContext : false;
  const mediaApiAvailable =
    typeof navigator !== "undefined" &&
    Boolean(navigator.mediaDevices && typeof navigator.mediaDevices.getUserMedia === "function");
  const isHttpsBlocked = !isSecure;

  useEffect(() => {
    if (mode !== "simulation" || !simRunning) return;
    const t = setInterval(() => tick(Date.now()), 1000);
    return () => clearInterval(t);
  }, [mode, simRunning]);

  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );

  const stopCameraTracks = () => {
    loopIdRef.current += 1;
    if (timerRef.current !== undefined) {
      window.clearTimeout(timerRef.current);
      timerRef.current = undefined;
    }
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  };

  useEffect(() => {
    return () => {
      stopCameraTracks();
    };
  }, []);

  // Ensure the stream is attached whenever the <video> element mounts or camera becomes active
  useEffect(() => {
    const el = videoRef.current;
    if (el && streamRef.current && el.srcObject !== streamRef.current) {
      el.srcObject = streamRef.current;
      void el.play().catch(() => {});
    }
  }, [mode, cameraState]);

  const scheduleNextFrame = (loopId: number, delayMs: number) => {
    if (loopIdRef.current !== loopId) return;
    timerRef.current = window.setTimeout(() => {
      void analyzeNextFrame(loopId);
    }, delayMs);
  };

  const analyzeNextFrame = async (loopId: number) => {
    if (loopIdRef.current !== loopId) return;
    const videoEl = videoRef.current;
    if (!videoEl || !streamRef.current || videoEl.readyState < 2 || videoEl.videoWidth === 0) {
      scheduleNextFrame(loopId, 250);
      return;
    }

    if (!backendConnectedRef.current) {
      setLiveInferenceError(
        "Backend disconnected. Camera preview is active, but YOLOv8 detection requires the FastAPI server.",
      );
      scheduleNextFrame(loopId, 1500);
      return;
    }

    const srcW = videoEl.videoWidth;
    const srcH = videoEl.videoHeight;
    const maxW = 640;
    const scale = srcW > maxW ? maxW / srcW : 1;
    const targetW = Math.max(1, Math.round(srcW * scale));
    const targetH = Math.max(1, Math.round(srcH * scale));

    if (!captureCanvasRef.current) {
      captureCanvasRef.current = document.createElement("canvas");
    }
    const canvas = captureCanvasRef.current;
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      setLiveInferenceError("Could not acquire canvas context to capture camera frame.");
      scheduleNextFrame(loopId, 1500);
      return;
    }
    ctx.drawImage(videoEl, 0, 0, targetW, targetH);

    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob((b) => resolve(b), "image/jpeg", 0.78),
    );
    if (loopIdRef.current !== loopId) return;
    if (!blob) {
      setLiveInferenceError("Failed to encode webcam frame as JPEG.");
      scheduleNextFrame(loopId, 1000);
      return;
    }

    const controller = new AbortController();
    abortRef.current = controller;
    const requestTimeout = window.setTimeout(() => controller.abort(), 15000);

    try {
      const preset = corridorPresets[corridorRef.current] ?? corridorPresets.missing;
      const shouldCreate = emitHazardsRef.current;
      const isReset = firstFrameRef.current;
      const result = await fogGuardApi.processFrame(blob, {
        confidence: 0.25,
        enableTracking: true,
        resetTracker: isReset,
        persistMedia: false,
        includeAnnotated: false,
        vehicleId: assignedVehicleRef.current,
        location: preset.status === "missing" ? undefined : corridorRef.current,
        locationStatus: preset.status,
        mapX: preset.mapX,
        mapY: preset.mapY,
        createHazards: shouldCreate,
        signal: controller.signal,
      });
      if (loopIdRef.current !== loopId) return;
      firstFrameRef.current = false;
      setLiveResult(result);
      setLiveInferenceError("");
      setLiveFramesAnalyzed((count) => count + 1);
      setLastFrameAt(Date.now());
      onLiveFogRef.current(result.fog, "Live camera frame");
      if (result.created_hazards.length > 0) {
        onAnalyzedRef.current(result.created_hazards[0].hazard_id);
      }
      scheduleNextFrame(loopId, 250);
    } catch (err) {
      if (loopIdRef.current !== loopId) return;
      const aborted = err instanceof DOMException && err.name === "AbortError";
      setLiveInferenceError(
        aborted
          ? "Detection request timed out waiting for the backend YOLOv8 server."
          : err instanceof Error
            ? err.message
            : "Backend frame detection failed.",
      );
      scheduleNextFrame(loopId, 1500);
    } finally {
      window.clearTimeout(requestTimeout);
      if (abortRef.current === controller) abortRef.current = null;
    }
  };

  const startCamera = async () => {
    stopCameraTracks();
    upload("");
    setVideoResult(null);
    setUploadError("");
    setProcessing(false);
    setLiveResult(null);
    setLiveInferenceError("");
    setLiveFramesAnalyzed(0);
    setLastFrameAt(null);
    setCameraError("");
    firstFrameRef.current = true;
    onModeChange("camera");

    if (!window.isSecureContext) {
      setCameraState("insecure");
      setCameraError(
        `Webcam access is blocked by your browser because this page is served over plain HTTP (${window.location.origin}). Browsers require HTTPS (or localhost) for navigator.mediaDevices.getUserMedia().`,
      );
      return;
    }

    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
      setCameraState("unsupported");
      setCameraError("This browser does not support live camera access (MediaDevices getUserMedia API unavailable).");
      return;
    }

    setCameraState("starting");
    const myLoopId = loopIdRef.current;

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 640 },
          height: { ideal: 480 },
        },
        audio: false,
      });

      if (loopIdRef.current !== myLoopId) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

      streamRef.current = stream;
      const [videoTrack] = stream.getVideoTracks();
      if (videoTrack) {
        videoTrack.addEventListener("ended", () => {
          if (loopIdRef.current === myLoopId) {
            stopCameraTracks();
            setCameraState("error");
            setCameraError("Camera stream ended or device was disconnected.");
            setLiveResult(null);
          }
        });
      }

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play().catch(() => {});
      }

      setCameraState("active");
      scheduleNextFrame(myLoopId, 200);
    } catch (err) {
      if (loopIdRef.current !== myLoopId) return;
      const name = err instanceof DOMException ? err.name : "";
      let message = "Unable to access camera.";
      if (name === "NotAllowedError" || name === "PermissionDeniedError") {
        message =
          "Camera permission was denied. Allow camera access in your browser site settings, then click Restart Camera.";
      } else if (name === "NotFoundError" || name === "DevicesNotFoundError") {
        message =
          "No camera device was found on this system. Connect a webcam or use Upload Video / Simulation mode.";
      } else if (name === "NotReadableError" || name === "TrackStartError") {
        message =
          "The camera is already in use by another application or browser tab. Close it and click Restart Camera.";
      } else if (name === "OverconstrainedError") {
        message = "Requested camera resolution is not supported by this device.";
      } else if (name === "SecurityError") {
        message = "Browser security policy blocked webcam access. Use HTTPS or localhost.";
      } else if (err instanceof Error && err.message) {
        message = err.message;
      }
      setCameraState(name === "SecurityError" ? "insecure" : "error");
      setCameraError(message);
    }
  };

  const stopCamera = () => {
    stopCameraTracks();
    setCameraState("idle");
    setCameraError("");
    setLiveResult(null);
    setLiveInferenceError("");
    setLiveFramesAnalyzed(0);
    setLastFrameAt(null);
    onModeChange("idle");
  };

  const handleUpload = async (file: File) => {
    stopCameraTracks();
    setCameraState("idle");
    setCameraError("");
    setLiveResult(null);
    setLiveInferenceError("");
    const objectUrl = URL.createObjectURL(file);
    upload(objectUrl);
    onModeChange("video");
    setUploadError("");
    setVideoResult(null);
    setFrameIdx(0);
    setViewMode("Annotated frames");
    if (!backendConnected) return;
    setProcessing(true);
    try {
      const preset = corridorPresets[corridor] ?? corridorPresets.missing;
      const result = await fogGuardApi.processVideo(file, {
        vehicleId: assignedVehicle,
        location: preset.status === "missing" ? undefined : corridor,
        locationStatus: preset.status,
        mapX: preset.mapX,
        mapY: preset.mapY,
        createHazards: true,
      });
      setVideoResult(result);
      setFrameIdx(0);
      onAnalyzed(result.created_hazards[0]?.hazard_id);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Failed to process video");
      setViewMode("Original video");
    } finally {
      setProcessing(false);
    }
  };

  const openSimulation = () => {
    stopCameraTracks();
    setCameraState("idle");
    setCameraError("");
    setLiveResult(null);
    setLiveInferenceError("");
    upload("");
    setVideoResult(null);
    setUploadError("");
    setProcessing(false);
    onModeChange("simulation");
  };

  const exitToIdle = () => {
    stopCameraTracks();
    setCameraState("idle");
    setCameraError("");
    setLiveResult(null);
    setLiveInferenceError("");
    setLiveFramesAnalyzed(0);
    setLastFrameAt(null);
    upload("");
    setVideoResult(null);
    setUploadError("");
    setProcessing(false);
    onModeChange("idle");
  };

  const currentFrame = videoResult?.annotated_frames[frameIdx] ?? null;
  const headerTitle =
    mode === "camera"
      ? `Live Camera · ${assignedVehicle}`
      : mode === "video"
        ? videoResult?.filename ?? "Uploaded road video"
        : mode === "simulation"
          ? `Simulation Preview · ${assignedVehicle}`
          : "Camera & Detection Console";

  const statusBadge =
    mode === "camera"
      ? cameraState === "active"
        ? liveInferenceError
          ? { text: "Camera Live · API Issue", color: yellow }
          : liveResult
            ? { text: "Live Camera · YOLOv8", color: green }
            : { text: "Camera Live · Connecting", color: cyan }
        : cameraState === "starting"
          ? { text: "Requesting Camera", color: cyan }
          : cameraState === "insecure"
            ? { text: "HTTPS Required", color: yellow }
            : { text: "Camera Error", color: red }
      : mode === "video"
        ? processing
          ? { text: "Processing YOLO + OpenCV", color: cyan }
          : videoResult
            ? { text: "YOLO + OpenCV Inference", color: green }
            : uploadError
              ? { text: "Inference Error", color: red }
              : { text: "Local preview", color: yellow }
        : mode === "simulation"
          ? { text: simRunning ? "Simulation · Demo" : "Simulation Paused", color: yellow }
          : { text: "Idle · No Source", color: blue };

  return (
    <div className="pair">
      <Card
        title={headerTitle}
        icon={mode === "camera" && cameraState === "active" ? Camera : ScanIcon}
        action={<Badge text={statusBadge.text} color={statusBadge.color} />}
      >
        {mode === "simulation" && <Tabs items={["Highway", "City street"]} value={angle} set={change} />}
        {mode === "video" && url && videoResult && (
          <Tabs
            items={["Annotated frames", "Original video"]}
            value={viewMode}
            set={setViewMode}
          />
        )}

        {mode === "camera" ? (
          cameraState === "active" ? (
            <div className="camera-stage">
              <div className="camera-frame-box">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="live-video"
                />
                {liveResult &&
                  liveResult.detections.map((d, idx) => {
                    const color = detectionCategoryColor(d.category);
                    const boxTop = d.bbox.y1_norm * 100;
                    const labelInside = boxTop < 8;
                    return (
                      <div
                        key={`${d.class_name}-${d.track_id ?? "u"}-${idx}`}
                        className="det-box live-det-box"
                        style={{
                          left: `${d.bbox.x1_norm * 100}%`,
                          top: `${boxTop}%`,
                          width: `${Math.max(0.5, (d.bbox.x2_norm - d.bbox.x1_norm) * 100)}%`,
                          height: `${Math.max(0.5, (d.bbox.y2_norm - d.bbox.y1_norm) * 100)}%`,
                          color,
                        }}
                      >
                        <b
                          style={{
                            background: color,
                            top: labelInside ? 2 : -22,
                          }}
                        >
                          {d.display_label}
                          {d.track_id !== null ? ` #${d.track_id}` : ""} · {d.confidence_pct}%
                        </b>
                      </div>
                    );
                  })}
                <span className="scene-mode-pill live-pill">
                  {liveResult ? "LIVE CAMERA · REAL YOLOV8" : "LIVE CAMERA · AWAITING INFERENCE"}
                </span>
              </div>
            </div>
          ) : (
            <div className="camera-placeholder">
              {cameraState === "starting" ? (
                <>
                  <RefreshCw size={34} color={cyan} className="animate-spin" />
                  <h3>Requesting webcam permission…</h3>
                  <p>Allow camera access in the browser prompt to start real-time YOLOv8 detection.</p>
                </>
              ) : cameraState === "insecure" ? (
                <>
                  <Lock size={34} color={yellow} />
                  <h3>HTTPS Required for Live Camera</h3>
                  <p>{cameraError}</p>
                  <p className="camera-hint">
                    Use an HTTPS URL (CloudFront / ALB with ACM certificate / Nginx + Let&apos;s Encrypt) or open
                    the app on <code>http://localhost</code>. You can still process real road videos below via{" "}
                    <strong>Upload Video</strong>, or inspect the clearly labelled <strong>Simulation Mode</strong>.
                  </p>
                </>
              ) : (
                <>
                  <CameraOff size={34} color={red} />
                  <h3>{cameraState === "unsupported" ? "Camera API Unavailable" : "Camera Not Connected"}</h3>
                  <p>{cameraError || "Could not start the camera stream."}</p>
                </>
              )}
            </div>
          )
        ) : mode === "video" && url ? (
          videoResult && viewMode === "Annotated frames" && currentFrame ? (
            <div className="scene">
              <img
                src={currentFrame.image_base64}
                alt={`YOLOv8 annotated frame ${currentFrame.frame_index}`}
              />
            </div>
          ) : (
            <video src={url} controls />
          )
        ) : mode === "simulation" ? (
          <Scene street={street} />
        ) : (
          <div className="camera-placeholder">
            <Camera size={38} color={cyan} />
            <h3>No Live Camera Connected</h3>
            <p>
              Start your webcam for real-time YOLOv8 + ByteTrack detection and OpenCV fog estimation, upload a
              recorded road video, or open the clearly labelled simulation demo.
            </p>
            {isHttpsBlocked && (
              <p className="camera-hint warning">
                <Lock size={14} /> Current origin uses plain HTTP ({typeof window !== "undefined" ? window.location.origin : "http"}).
                Browsers require HTTPS or <code>localhost</code> for live webcam access. Upload Video works over HTTP.
              </p>
            )}
            {!isHttpsBlocked && !mediaApiAvailable && (
              <p className="camera-hint warning">
                MediaDevices camera API is not available in this browser.
              </p>
            )}
          </div>
        )}

        {mode === "video" && url && videoResult && viewMode === "Annotated frames" && videoResult.annotated_frames.length > 1 && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--line)] px-5 py-3 text-xs text-[var(--muted)]">
            <span>
              Keyframe {frameIdx + 1} of {videoResult.annotated_frames.length} · Frame #
              {currentFrame?.frame_index} ({currentFrame?.timestamp_sec}s) ·{" "}
              {currentFrame?.detections.length ?? 0} detections
            </span>
            <div className="flex gap-2">
              <button
                className="rounded border border-[#2c3f58] px-3 py-1.5 text-white disabled:opacity-40"
                disabled={frameIdx === 0}
                onClick={() => setFrameIdx((i) => Math.max(0, i - 1))}
              >
                Prev frame
              </button>
              <button
                className="rounded border border-[#2c3f58] px-3 py-1.5 text-white disabled:opacity-40"
                disabled={frameIdx >= videoResult.annotated_frames.length - 1}
                onClick={() =>
                  setFrameIdx((i) => Math.min(videoResult.annotated_frames.length - 1, i + 1))
                }
              >
                Next frame
              </button>
            </div>
          </div>
        )}

        {backendConnected && (mode === "camera" || mode === "video" || mode === "idle") && (
          <div className="flex flex-wrap items-center gap-3 border-t border-[var(--line)] px-5 py-3 text-xs text-[var(--muted)]">
            <span>Reporter (simulated vehicle): <strong className="text-white">{assignedVehicle}</strong></span>
            <select
              aria-label="Corridor context for detection"
              className="!m-0 !w-auto !py-1.5 !text-xs"
              value={corridor}
              disabled={processing}
              onChange={(ev) => setCorridor(ev.target.value)}
            >
              {Object.entries(corridorPresets).map(([key, cfg]) => (
                <option key={key} value={key}>
                  {cfg.label}
                </option>
              ))}
            </select>
            {mode === "camera" && (
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[var(--muted)]">
                <input
                  type="checkbox"
                  className="!m-0 !w-4 !p-0 accent-cyan-400"
                  checked={emitCameraHazards}
                  onChange={(ev) => setEmitCameraHazards(ev.target.checked)}
                />
                Create hazard records from camera detections
              </label>
            )}
          </div>
        )}

        <div className="actions">
          {mode === "camera" && (cameraState === "active" || cameraState === "starting") ? (
            <button className="danger-btn" onClick={stopCamera}>
              <Square size={16} />
              Stop Camera
            </button>
          ) : (
            <button className="primary" onClick={() => void startCamera()}>
              <Camera size={17} />
              {mode === "camera" ? "Restart Camera" : "Start Camera"}
            </button>
          )}
          <label className="focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-current">
            <Upload size={16} />
            {processing ? "Processing..." : "Upload Video"}
            <input
              className="sr-only"
              type="file"
              accept="video/*"
              disabled={processing}
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.currentTarget.value = "";
                if (f) void handleUpload(f);
              }}
            />
          </label>
          {mode === "simulation" ? (
            <>
              <button onClick={() => setSimRunning(!simRunning)}>
                {simRunning ? <Pause size={16} /> : <Play size={16} />}
                {simRunning ? "Pause Demo" : "Resume Demo"}
              </button>
              <button
                onClick={() => toggle(street ? "Demo alert. Pedestrian detected ahead." : undefined)}
              >
                {voice ? <Volume2 size={16} /> : <VolumeX size={16} />}
                {voice ? "Disable" : "Enable"} Alerts
              </button>
              <button onClick={exitToIdle}>Exit Simulation</button>
            </>
          ) : mode === "video" ? (
            <button onClick={exitToIdle}>Close Video</button>
          ) : (
            <button onClick={openSimulation}>Simulation Mode</button>
          )}
        </div>

        <p className="inset text-xs">
          {mode === "camera"
            ? cameraState === "active"
              ? liveInferenceError
                ? `Camera active · Inference notice: ${liveInferenceError}`
                : liveResult
                  ? `Real live inference (${liveResult.model_name} on ${liveResult.device.toUpperCase()}) · ${liveFramesAnalyzed} frame(s) analyzed · Latest ${liveResult.inference_time_ms.toFixed(0)} ms${lastFrameAt ? ` · ${clock(lastFrameAt)}` : ""}`
                  : "Camera stream active · Sending first frame to YOLOv8 backend…"
              : cameraError || "Camera is not currently streaming."
            : mode === "video"
              ? processing
                ? "Running frame-by-frame YOLOv8 object detection and OpenCV fog estimation on the backend..."
                : uploadError
                  ? `Backend inference failed: ${uploadError}`
                  : videoResult
                    ? `Real inference (${videoResult.model_name} on ${videoResult.device.toUpperCase()}) · ${videoResult.frames_processed}/${videoResult.total_frames} frames analyzed in ${videoResult.total_inference_time_ms.toFixed(0)} ms (${videoResult.avg_frame_inference_ms.toFixed(1)} ms/frame)`
                    : "Playback only. Backend is disconnected; detection and fog analysis require the FastAPI server."
              : mode === "simulation"
                ? `SIMULATION MODE · Illustrative demo frame · ${clock(time)} · Not live camera data`
                : "Idle · No camera connected. Click Start Camera or Upload Video to run real YOLOv8 inference."}
        </p>
      </Card>

      {mode === "camera" ? (
        <div className="stack">
          <Card
            title="Detected Objects"
            icon={Eye}
            action={
              <Badge
                text={
                  cameraState !== "active"
                    ? "Camera Off"
                    : liveResult
                      ? `${liveResult.total_detections} detected`
                      : "Waiting"
                }
                color={cameraState === "active" && liveResult ? cyan : blue}
              />
            }
          >
            {cameraState !== "active" ? (
              <p className="inset text-sm">
                No active webcam stream. Resolve the camera notice above and click Start Camera, or use Upload Video.
              </p>
            ) : liveInferenceError && !liveResult ? (
              <p className="inset text-sm text-[#ff9ca6]">{liveInferenceError}</p>
            ) : !liveResult ? (
              <p className="inset text-sm">Waiting for first analyzed frame from YOLOv8 backend…</p>
            ) : liveResult.detections.length === 0 ? (
              <p className="inset text-sm">
                No supported road or animal objects detected in the latest analyzed frame (confidence ≥ 25%).
              </p>
            ) : (
              <Rows
                data={Object.fromEntries(
                  liveResult.detections.map((d, idx) => [
                    `${d.display_label}${d.track_id !== null ? ` #${d.track_id}` : ` (${idx + 1})`}`,
                    `${d.confidence_pct}% · [${d.bbox.x1},${d.bbox.y1},${d.bbox.x2},${d.bbox.y2}]`,
                  ]),
                )}
              />
            )}
            {liveResult && liveInferenceError && (
              <p className="inset border-t border-[var(--line)] text-xs text-[#ffb547]">
                Latest frame error (showing last successful frame): {liveInferenceError}
              </p>
            )}
            <p className="inset border-t border-[var(--line)] text-xs">
              Real COCO YOLOv8n + ByteTrack detections only. Pretrained COCO does not include deer, elk, or moose.
            </p>
          </Card>

          <Card
            title="Fog Intelligence"
            icon={CloudFog}
            action={
              liveResult ? (
                <Badge text={liveResult.fog.fog_severity} color={fogBadgeColor(liveResult.fog.fog_severity)} />
              ) : (
                <Badge text="Awaiting Frame" color={blue} />
              )
            }
          >
            {liveResult ? (
              <>
                <Rows
                  data={{
                    "Fog severity": liveResult.fog.fog_severity,
                    "Fog score": `${liveResult.fog.fog_score}/100`,
                    "Visibility index": `${liveResult.fog.visibility_index}/100 (image-based)`,
                    "Distance in metres": "Not calibrated (webcam)",
                    "RMS contrast": String(liveResult.fog.indicators.rms_contrast),
                    "Edge sharpness": String(liveResult.fog.indicators.edge_sharpness),
                    "Dark-channel haze": String(liveResult.fog.indicators.dark_channel_mean),
                    ...(liveResult.fog.indicators.frame_delta !== null
                      ? { "Frame delta": String(liveResult.fog.indicators.frame_delta) }
                      : {}),
                  }}
                />
                <p className="inset border-t border-[var(--line)] text-xs">
                  {liveResult.fog.image_based_estimate} {liveResult.fog.explanation}
                </p>
              </>
            ) : (
              <p className="inset text-sm">
                Fog analytics update only after an actual camera frame is analyzed by the backend OpenCV pipeline.
              </p>
            )}
          </Card>
        </div>
      ) : mode === "video" && url ? (
        <div className="stack">
          <Card
            title="Detected Objects"
            icon={Eye}
            action={
              videoResult ? (
                <Badge text={`${videoResult.total_detections} detections`} color={cyan} />
              ) : undefined
            }
          >
            {processing ? (
              <p className="inset">Analyzing video frames with YOLOv8...</p>
            ) : uploadError ? (
              <p className="inset text-[#ff7c8a]">{uploadError}</p>
            ) : videoResult ? (
              <>
                {videoResult.class_summaries.length > 0 ? (
                  <Rows
                    data={Object.fromEntries(
                      videoResult.class_summaries.map((c) => [
                        `${c.display_label}${c.unique_tracks ? ` (${c.unique_tracks} tracks)` : ""}`,
                        `${c.total_detections} hits · max ${Math.round(c.max_confidence * 100)}%`,
                      ]),
                    )}
                  />
                ) : (
                  <p className="inset">No supported road/animal objects detected at confidence ≥ 25%.</p>
                )}
                {currentFrame && currentFrame.detections.length > 0 && (
                  <p className="inset border-t border-[var(--line)] text-xs">
                    Frame #{currentFrame.frame_index} boxes:{" "}
                    {currentFrame.detections
                      .slice(0, 6)
                      .map(
                        (d) =>
                          `${d.display_label}${d.track_id !== null ? ` #${d.track_id}` : ""} (${d.confidence_pct}%) [${d.bbox.x1},${d.bbox.y1},${d.bbox.x2},${d.bbox.y2}]`,
                      )
                      .join(" · ")}
                  </p>
                )}
                {videoResult.limitations[0] && (
                  <p className="inset border-t border-[var(--line)] text-xs">
                    {videoResult.limitations[0]}
                  </p>
                )}
              </>
            ) : (
              <p className="inset">Unavailable for local playback while backend is disconnected.</p>
            )}
          </Card>
          {videoResult && videoResult.created_hazards.length > 0 && (
            <Card
              title="Structured Hazard Events Emitted"
              icon={ShieldCheck}
              action={<Badge text={`${videoResult.created_hazards.length} created`} color={green} />}
            >
              {videoResult.created_hazards.map((hz) => (
                <button
                  key={hz.hazard_id}
                  className="line"
                  onClick={() => onInspectHazard(hz.hazard_id)}
                >
                  <ShieldCheck size={17} color={statusColor(hz.status)} />
                  <span>
                    {hz.hazard_id} · {hz.category} ({hz.confidence}%)
                    <small>
                      Session {hz.session_id} · Track #{hz.tracking_id ?? "—"} · Trust {hz.trust_score}/100 ({hz.status}) · Location: {hz.location_status}
                    </small>
                  </span>
                  <ArrowRight className="ml-auto" size={16} />
                </button>
              ))}
            </Card>
          )}
          {videoResult && (
            <Card
              title="Fog Intelligence"
              icon={CloudFog}
              action={<Badge text={videoResult.overall_fog.fog_severity} color={fogBadgeColor(videoResult.overall_fog.fog_severity)} />}
            >
              <Rows
                data={{
                  "Fog severity": videoResult.overall_fog.fog_severity,
                  "Fog score": `${videoResult.overall_fog.fog_score}/100`,
                  "Visibility index": `${videoResult.overall_fog.visibility_index}/100 (image-based)`,
                  "Distance in metres": "Not calibrated (uncalibrated camera)",
                  "RMS contrast": String(videoResult.overall_fog.indicators.rms_contrast),
                  "Dark-channel haze": String(videoResult.overall_fog.indicators.dark_channel_mean),
                }}
              />
              <p className="inset border-t border-[var(--line)] text-xs">
                {videoResult.overall_fog.image_based_estimate}{" "}
                {videoResult.overall_fog.explanation}
              </p>
            </Card>
          )}
        </div>
      ) : mode === "simulation" ? (
        <div className="stack">
          <Card
            title="Detected Objects (Simulated)"
            icon={Eye}
            action={<Badge text="Demo Data" color={yellow} />}
          >
            <Rows
              data={
                street
                  ? { "Motorcycle #51 (sim)": "93%", "Pedestrian #52 (sim)": "97%" }
                  : { "Animal · Deer #41 (sim)": "98% · 24 m", "Car #42 (sim)": "95%", "Truck #43 (sim)": "89%" }
              }
            />
            <p className="inset border-t border-[var(--line)] text-xs">
              These are static demo values for Simulation Mode only — not live camera or YOLOv8 detections.
            </p>
          </Card>
          <Card
            title="Fog Intelligence (Simulated)"
            icon={CloudFog}
            action={<Badge text="Simulated" color={yellow} />}
          >
            <Rows
              data={{
                Density: street ? "Moderate fog (simulated)" : "Dense fog (simulated)",
                Visibility: street ? "125 m (simulated)" : "85 m (simulated)",
                "Collision risk": (
                  <Badge text={street ? "Medium" : "Critical"} color={street ? yellow : red} />
                ),
              }}
            />
          </Card>
        </div>
      ) : (
        <div className="stack">
          <Card title="Detected Objects" icon={Eye} action={<Badge text="Idle" color={blue} />}>
            <p className="inset text-sm">
              No active detection source. Click <strong>Start Camera</strong> to run live YOLOv8 + ByteTrack
              inference, or <strong>Upload Video</strong> to analyze a road video clip.
            </p>
          </Card>
          <Card title="Fog Intelligence" icon={CloudFog} action={<Badge text="No Data" color={blue} />}>
            <p className="inset text-sm">
              No analyzed frames yet. Fog metrics are only populated from real OpenCV frame analysis when a live
              camera or uploaded video is active.
            </p>
          </Card>
        </div>
      )}
    </div>
  );
}
const ScanIcon = icons[1];
function Collision() {
  return (
    <>
      <div className="pair">
        <Card title="Object Trajectory" icon={Navigation}>
          <Scene trajectory />
          <div className="callout" style={{ color: red }}>
            Driver warning: Deer crossing ahead. Slow down immediately.
          </div>
        </Card>
        <Card
          title="Collision Risk"
          icon={TriangleAlert}
          action={<Badge text="Critical" color={red} />}
        >
          <div className="center">
            <b className="score" style={{ color: red }}>
              2.8 s
            </b>
            <small>Estimated time to collision · Simulated</small>
          </div>
          <Rows
            data={{
              Object: "Deer #41",
              Movement: "Crossing right to left",
              Distance: "24 m",
              "Closing speed": "30.9 km/h",
            }}
          />
        </Card>
      </div>
      <div className="pair">
        <Card title="Risk Timeline · TTC (seconds)" icon={Activity}>
          <Chart
            values={[9, 8, 7, 6.6, 4, 3.5, 2.8]}
            color={red}
            labels={["−6s", "−5s", "−4s", "−3s", "−2s", "−1s", "Now"]}
          />
        </Card>
        <Card title="Previous Risk Events" icon={History}>
          <Rows
            data={{
              "Stopped vehicle": "Critical · 2 min ago",
              Pedestrian: "High · 7 min ago",
              Truck: "Medium · 12 min ago",
            }}
          />
        </Card>
      </div>
    </>
  );
}
function Analytics({
  visibilityData,
  visibilityAnalysis,
}: {
  visibilityData: BackendVisibility | null;
  visibilityAnalysis: VisibilityAnalyzeResponse | null;
}) {
  const [range, set] = useState("Today");
  const daily = range === "Today";
  const trend = visibilityData?.trends?.[range];
  const frequency = visibilityData?.historical_hazard_frequency;
  return (
    <>
      {visibilityAnalysis?.has_analyzed_media && (
        <Card
          title={`Latest Image-Based Fog Analysis · ${visibilityAnalysis.filename ?? "Uploaded media"}`}
          icon={CloudFog}
          action={<Badge text={visibilityAnalysis.fog_severity} color={cyan} />}
        >
          <Rows
            data={{
              "Fog severity": visibilityAnalysis.fog_severity,
              "Fog score": `${visibilityAnalysis.fog_score}/100`,
              "Visibility index": `${visibilityAnalysis.visibility_index}/100 (uncalibrated image-based)`,
              "RMS contrast": String(visibilityAnalysis.indicators?.rms_contrast ?? "—"),
              "Edge sharpness": String(visibilityAnalysis.indicators?.edge_sharpness ?? "—"),
              "Dark-channel haze": String(visibilityAnalysis.indicators?.dark_channel_mean ?? "—"),
            }}
          />
          <p className="inset border-t border-[var(--line)] text-xs">
            {visibilityAnalysis.image_based_estimate} {visibilityAnalysis.explanation}
          </p>
        </Card>
      )}
      <Tabs items={["Today", "Last 7 days", "Last 30 days"]} value={range} set={set} />
      <div className="pair">
        <Card title="Visibility Trend · meters" icon={Eye}>
          <Chart
            values={
              trend?.values ??
              (daily
                ? [210, 180, 160, 90, 110, 85, 92, 154]
                : range === "Last 7 days"
                  ? [90, 105, 160, 175, 98, 69, 85]
                  : [180, 230, 145, 85])
            }
            labels={
              trend?.labels ??
              (daily
                ? ["00h", "03h", "06h", "09h", "12h", "15h", "18h", "21h"]
                : range === "Last 7 days"
                  ? ["−6d", "−5d", "−4d", "−3d", "−2d", "−1d", "Today"]
                  : ["Week 1", "Week 2", "Week 3", "Week 4"])
            }
          />
        </Card>
        <Distribution analytics percentages={visibilityData?.distribution_percentages} />
      </div>
      <div className="pair">
        <Card title="Fog Risk Heatmap · High-risk segments" icon={MapIcon}>
          {["I-84 East", "I-405 North", "I-5 South"].map((s, i) => (
            <div className="heat" key={s}>
              {s}
              {Array.from({ length: 12 }, (_, j) => (
                <i
                  key={j}
                  title={`${j * 2}:00 · ${fog[(j * i + j + range.length) % 4]}`}
                  style={{ background: shades[(j * i + j + range.length) % 4] }}
                />
              ))}
            </div>
          ))}
          <Rows
            data={Object.fromEntries(
              fog.map((s, i) => [
                s,
                ["Good visibility", "Moderate caution", "Reduced visibility", "High caution"][i],
              ]),
            )}
          />
        </Card>
        <Card title="Historical Hazard Frequency" icon={Activity}>
          <Chart
            bar
            color={blue}
            values={frequency?.values ?? [13, 25, 18, 39, 22, 16]}
            labels={frequency?.labels ?? ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]}
          />
        </Card>
      </div>
    </>
  );
}
const preferences = [
  "Driver alerts",
  "Audio warnings",
  "Notification badges",
  "Show vehicles on map",
  "Simulate vehicle movement",
];
export default function App() {
  const [page, setPage] = useState(readPage),
    [collapsed, collapse] = useState(false),
    [drawer, show] = useState(false),
    [dialog, open] = useState(""),
    [item, pick] = useState(0),
    [q, search] = useState(""),
    [time, tick] = useState(Date.now()),
    [prefs, save] = useState([true, false, true, true, true]),
    [user, rename] = useState("Alex Morgan"),
    [car, assign] = useState("FG-101"),
    [seen, read] = useState(false),
    [reviewed, review] = useState<string[]>([]),
    [hazardsList, setHazardsList] = useState<UiHazardEvent[]>(fallbackEvents),
    [fleetList, setFleetList] = useState<UiFleetVehicle[]>(fallbackFleet),
    [visibilityData, setVisibilityData] = useState<BackendVisibility | null>(null),
    [visibilityAnalysis, setVisibilityAnalysis] = useState<VisibilityAnalyzeResponse | null>(null),
    [trustNetwork, setTrustNetwork] = useState<BackendTrustNetwork | null>(null),
    [backendConnected, setBackendConnected] = useState(false),
    [wsConnected, setWsConnected] = useState(false),
    [detectionMode, setDetectionMode] = useState<DetectionMode>("idle"),
    [selectedHazardId, setSelectedHazardId] = useState(""),
    [liveWarning, setLiveWarning] = useState<string>("");
  const selectedHazardRef = useRef("");
  useEffect(() => {
    selectedHazardRef.current = selectedHazardId;
  }, [selectedHazardId]);
  const heading = useRef<HTMLHeadingElement>(null);
  const nav = useRef<HTMLElement>(null);
  const sheet = useRef<HTMLElement>(null);
  const showPage = (i: number) => {
    setPage(i);
    show(false);
    open("");
    window.scrollTo(0, 0);
    requestAnimationFrame(() => heading.current?.focus({ preventScroll: true }));
  };
  const go = (i: number) => {
    if (window.location.hash !== routeHref(i)) window.history.pushState(null, "", routeHref(i));
    showPage(i);
  };
  const hazard = (i: number) => {
      pick(i);
      open("Hazard details");
    },
    vehicle = (i: number) => {
      pick(i);
      open("Vehicle profile");
    };
  const toggle = (
    i: number,
    message = "Demo alert. Deer crossing ahead. Visibility 85 meters.",
  ) => {
    save(prefs.map((v, j) => (i === j ? !v : v)));
    if (i === 1 && "speechSynthesis" in window) {
      speechSynthesis.cancel();
      if (!prefs[i]) speechSynthesis.speak(new SpeechSynthesisUtterance(message));
    }
  };
  useEffect(() => {
    const t = setInterval(() => tick(Date.now()), 1000);
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        open("");
        show(false);
      }
    };
    window.addEventListener("keydown", key);
    const onRoute = () => showPage(readPage());
    window.addEventListener("hashchange", onRoute);
    const desktop = window.matchMedia("(min-width: 981px)");
    const closeDrawer = () => { if (desktop.matches) show(false); };
    desktop.addEventListener("change", closeDrawer);
    return () => {
      clearInterval(t);
      window.removeEventListener("keydown", key);
      window.removeEventListener("hashchange", onRoute);
      desktop.removeEventListener("change", closeDrawer);
    };
  }, []);
  useEffect(() => {
    let active = true;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | undefined;

    const refreshBackend = async (focusHazardId?: string) => {
      try {
        const targetId = focusHazardId ?? (selectedHazardRef.current || undefined);
        const [, hazards, vehicles, visibility, visibilityAnalyze, alerts, trust] = await Promise.all([
          fogGuardApi.health(),
          fogGuardApi.hazards(),
          fogGuardApi.vehicles(),
          fogGuardApi.visibility(),
          fogGuardApi.visibilityAnalyze(),
          fogGuardApi.alerts(),
          fogGuardApi.trustNetwork(targetId),
        ]);
        if (!active) return;
        setHazardsList(hazards.map(mapBackendHazardToUiEvent));
        setFleetList(vehicles.map(mapBackendVehicleToUiFleet));
        setVisibilityData(visibility);
        setVisibilityAnalysis(visibilityAnalyze);
        setTrustNetwork(trust);
        if (focusHazardId) setSelectedHazardId(focusHazardId);
        review(alerts.filter((a) => a.reviewed).map((a) => a.hazard_id));
        setBackendConnected(true);
      } catch {
        if (!active) return;
        setBackendConnected(false);
        setHazardsList(fallbackEvents);
        setFleetList(fallbackFleet);
        setVisibilityData(null);
        setVisibilityAnalysis(null);
        setTrustNetwork(null);
      }
    };

    const connectWebSocket = () => {
      if (!active) return;
      try {
        socket = new WebSocket(WS_BASE_URL);
        socket.onopen = () => {
          if (!active) return;
          setWsConnected(true);
          setBackendConnected(true);
        };
        socket.onmessage = (event) => {
          if (!active) return;
          try {
            const msg = JSON.parse(event.data) as { event?: string; data?: unknown };
            if (
              (msg.event === "hazard_created" ||
                msg.event === "hazard_detected" ||
                msg.event === "hazard_report_received" ||
                msg.event === "hazard_corroborated" ||
                msg.event === "hazard_expired") &&
              msg.data
            ) {
              const mapped = mapBackendHazardToUiEvent(msg.data as BackendHazard);
              setHazardsList((prev) => [mapped, ...prev.filter((h) => h.id !== mapped.id)]);
              const inspectId = selectedHazardRef.current || mapped.id;
              fogGuardApi.trustNetwork(inspectId).then((t) => active && setTrustNetwork(t)).catch(() => {});
            } else if (msg.event === "hazard_warning" && msg.data) {
              const w = msg.data as { message?: string };
              if (w.message) setLiveWarning(w.message);
            } else if (
              (msg.event === "vehicle_created" || msg.event === "vehicle_updated") &&
              msg.data
            ) {
              const mapped = mapBackendVehicleToUiFleet(msg.data as BackendVehicle);
              setFleetList((prev) => {
                const idx = prev.findIndex((v) => v.id === mapped.id);
                if (idx >= 0) {
                  const next = [...prev];
                  next[idx] = mapped;
                  return next;
                }
                return [mapped, ...prev];
              });
            }
          } catch {
            // Ignore malformed WebSocket payloads
          }
        };
        socket.onclose = () => {
          if (!active) return;
          setWsConnected(false);
          void refreshBackend();
          reconnectTimer = window.setTimeout(() => {
            if (active) {
              void refreshBackend();
              connectWebSocket();
            }
          }, 8000);
        };
        socket.onerror = () => {
          socket?.close();
        };
      } catch {
        setWsConnected(false);
      }
    };

    void refreshBackend();
    connectWebSocket();

    return () => {
      active = false;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      socket?.close();
    };
  }, []);
  useEffect(() => {
    document.title = `${names[page]} | FogGuard AI`;
  }, [page]);
  const modalOpen = Boolean(dialog);
  useEffect(() => {
    if (!modalOpen && !drawer) return;
    const region = modalOpen ? sheet.current : nav.current;
    if (!region) return;
    const previous = document.activeElement;
    const controls = () => Array.from(region.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled])',
    )).filter((el) => el.getClientRects().length > 0);
    (region.querySelector<HTMLInputElement>("input") ?? controls()[0])?.focus();
    const trap = (event: KeyboardEvent) => {
      if (event.key !== "Tab") return;
      const items = controls();
      const index = items.indexOf(document.activeElement as HTMLElement);
      if (index < 0 || (event.shiftKey ? index === 0 : index === items.length - 1)) {
        event.preventDefault();
        (event.shiftKey ? items.at(-1) : items[0])?.focus();
      }
    };
    region.addEventListener("keydown", trap);
    return () => {
      region.removeEventListener("keydown", trap);
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus({ preventScroll: true });
    };
  }, [modalOpen, drawer]);
  const date = new Date(time),
    now = useRef(Date.now()).current,
    e = hazardsList[item] ?? hazardsList[0],
    v = fleetList[item] ?? fleetList[0];
  const match = (s: string) => s.toLowerCase().includes(q.toLowerCase());
  const results = [
    ...names.map((s, i) => ({ s, click: () => go(i) })),
    ...hazardsList.map((ev, i) => ({ s: ev.name + " · " + ev.location, click: () => hazard(i) })),
    ...fleetList.map((f, i) => ({ s: f.id + " · " + f.location, click: () => vehicle(i) })),
  ].filter((r) => match(r.s));
  const mapProps = {
    go,
    hazard,
    vehicle,
    layers: prefs[3],
    moving: prefs[4],
    hazardsList,
    fleetList,
  };
  return (
    <div className={"shell " + (collapsed ? "collapsed " : "") + (drawer ? "opened" : "")}>
      {drawer && <div className="overlay" onClick={() => show(false)} />}
      <aside id="platform-sidebar" ref={nav} inert={modalOpen}>
        <button className="brand" onClick={() => go(0)}>
          <svg width="37" height="40" viewBox="0 0 40 44" fill="none">
            <path d="M20 2L37 8V19Q36 32 20 41Q4 32 3 19V8Z" stroke={cyan} strokeWidth="3" />
            <path fill={cyan} d="M18 10L7 29L13 35ZM22 10L33 29L27 35Z" />
            <path stroke="white" strokeWidth="2" d="M20 17v4m0 4v6m0 3v5" />
          </svg>
          <span>
            FogGuard <em>AI</em>
          </span>
        </button>
        {drawer && <button className="drawer-close" aria-label="Close navigation" onClick={() => show(false)}><X /></button>}
        <nav aria-label="Platform pages">
          {names.map((name, i) => {
            const Icon = icons[i];
            return (
              <div key={name}>
                {[0, 4, 8].includes(i) && (
                  <small>{i === 0 ? "Monitoring" : i === 4 ? "Intelligence" : "System"}</small>
                )}
                <a
                  href={routeHref(i)}
                  aria-label={name}
                  title={name}
                  aria-current={page === i ? "page" : undefined}
                  className={page === i ? "active" : ""}
                  onClick={(event) => {
                    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                    event.preventDefault();
                    go(i);
                  }}
                >
                  <Icon />
                  <span>{name}</span>
                  {i === 7 && prefs[2] && !seen && <b>3</b>}
                </a>
              </div>
            );
          })}
        </nav>
        <div className="sidefoot">
          <div
            className="status-panel"
            title={`Backend: ${backendConnected ? "Connected" : "Disconnected"} | WebSocket: ${wsConnected ? "Connected" : "Disconnected"} | Detection: ${detectionModeLabel[detectionMode]}`}
          >
            <Radio
              size={18}
              className="status-icon"
              color={
                detectionMode === "camera"
                  ? cyan
                  : backendConnected
                    ? green
                    : red
              }
            />
            <div className="status-lines">
              <div>
                <span>Backend</span>
                <strong style={{ color: backendConnected ? green : red }}>
                  <i style={{ background: backendConnected ? green : red }} />
                  {backendConnected ? "Connected" : "Disconnected"}
                </strong>
              </div>
              <div>
                <span>WebSocket</span>
                <strong style={{ color: wsConnected ? green : yellow }}>
                  <i style={{ background: wsConnected ? green : yellow }} />
                  {wsConnected ? "Connected" : "Disconnected"}
                </strong>
              </div>
              <div>
                <span>Detection</span>
                <strong
                  style={{
                    color:
                      detectionMode === "camera" || detectionMode === "video"
                        ? cyan
                        : detectionMode === "simulation"
                          ? yellow
                          : "#93a5bf",
                  }}
                >
                  <i
                    style={{
                      background:
                        detectionMode === "camera" || detectionMode === "video"
                          ? cyan
                          : detectionMode === "simulation"
                            ? yellow
                            : "#627792",
                    }}
                  />
                  {detectionModeLabel[detectionMode]}
                </strong>
              </div>
            </div>
          </div>
          <button aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed} onClick={() => collapse(!collapsed)}>
            <ChevronsLeft />
            <span>Collapse sidebar</span>
          </button>
        </div>
      </aside>
      <main inert={modalOpen || drawer}>
        <div className="top">
          <button aria-label="Open navigation" aria-controls="platform-sidebar" aria-expanded={drawer} className="hamb" onClick={() => show(true)}>
            <Menu />
          </button>
          <div className="health">
            <i
              style={{
                color: backendConnected ? green : red,
                boxShadow: `0 0 0 4px ${backendConnected ? "#24d99a14" : "#ff536518"}`,
              }}
            />
            Backend: {backendConnected ? "Connected" : "Disconnected"}
          </div>
          <span className="divider" />
          <div className="health">
            <i
              style={{
                color: wsConnected ? green : yellow,
                boxShadow: `0 0 0 4px ${wsConnected ? "#24d99a14" : "#ffb54714"}`,
              }}
            />
            WS: {wsConnected ? "Connected" : "Disconnected"}
          </div>
          <span className="divider" />
          <div
            className="live"
            style={{
              color:
                detectionMode === "camera" || detectionMode === "video"
                  ? cyan
                  : detectionMode === "simulation"
                    ? yellow
                    : "#93a5bf",
            }}
          >
            <Radio size={16} />
            Detection: {detectionModeLabel[detectionMode]}
          </div>
          <div className="spacer" />
          <div className="date">
            <CalendarDays size={16} />
            {date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}
            <span>{clock(time)}</span>
          </div>
          <span className="divider" />
          <button
            aria-label="Search"
            onClick={() => {
              search("");
              open("Search");
            }}
          >
            <Search />
          </button>
          <button
            aria-label="Notifications"
            className="bell"
            onClick={() => {
              read(true);
              open("Notifications");
            }}
          >
            <Bell />
            {prefs[2] && !seen && <i />}
          </button>
          <button className="profile" onClick={() => open("Account")}>
            <b>
              {user
                .split(" ")
                .map((s) => s[0])
                .join("")
                .slice(0, 2)}
            </b>
            <ChevronDown size={15} />
          </button>
        </div>
        <div className="content">
          <div className="intro">
            <div>
              <h1 ref={heading} tabIndex={-1} className="focus:outline-none">
                {page ? (
                  names[page]
                ) : (
                  <>
                    Good afternoon, Welcome to FogGuard <em>AI</em>
                  </>
                )}
              </h1>
              <p>
                {page
                  ? [
                      "",
                      detectionMode === "camera"
                        ? "Live webcam stream · Real YOLOv8 + ByteTrack + OpenCV inference"
                        : detectionMode === "video"
                          ? "Uploaded road video · Real YOLOv8 + ByteTrack + OpenCV inference"
                          : detectionMode === "simulation"
                            ? "Simulation mode · Illustrative demo data only (no live camera connected)"
                            : "Idle · Connect a live camera, upload a road video, or open simulation mode",
                      "Simulated road conditions · Portland, OR",
                      "From independent observations to a verified driver warning.",
                      "Simulated fleet telemetry and hazard exposure",
                      "Illustrative measurements · No sensor connected",
                      "Simulated visibility and road conditions",
                      "Simulated deliveries · Illustrative trust scores",
                      "Demo preferences apply during this session.",
                    ][page]
                  : "Predictive intelligence for safer roads in low-visibility conditions."}
              </p>
            </div>
            {!page && (
              <button className="region" onClick={() => go(3)}>
                <Network size={16} />
                Hazard Trust Network
                <ArrowUpRight size={15} />
              </button>
            )}
          </div>
          {liveWarning && (
            <div className="flex items-center justify-between gap-3 rounded-xl border border-[#2a5c73] bg-[#0d2236] px-4 py-3 text-sm text-[#a6f0ff]">
              <span className="flex items-center gap-2">
                <TriangleAlert size={16} color={yellow} />
                {liveWarning}
              </span>
              <button aria-label="Dismiss warning" onClick={() => setLiveWarning("")}>
                <X size={15} />
              </button>
            </div>
          )}
          {
            [
              <>
                <div className="driver">
                  <button onClick={() => toggle(1)}>
                    {prefs[1] ? <Volume2 /> : <VolumeX />}Voice alerts {prefs[1] ? "on" : "off"} ·
                    Demo
                  </button>
                  {prefs[0] && (
                    <button onClick={() => go(5)}>
                      <TriangleAlert color={red} />
                      Deer ahead · Critical risk · 24 m<ChevronRight />
                    </button>
                  )}
                </div>
                <Metrics go={go} hazardsList={hazardsList} fleetList={fleetList} />
                <div className="pair overview">
                  <MapPanel {...mapProps} />
                  <Visibility
                    visibilityData={visibilityData}
                    visibilityAnalysis={visibilityAnalysis}
                  />
                </div>
                <div className="pair">
                  <Events now={now} go={go} select={hazard} hazardsList={hazardsList} />
                  <Card
                    title="Hazard Trust Network"
                    icon={Network}
                    action={
                      <button
                        aria-label="Open trust network"
                        className="link"
                        onClick={() => go(3)}
                      >
                        <ArrowUpRight />
                      </button>
                    }
                  >
                    <button className="networkPreview" onClick={() => go(3)}>
                      <Nodes />
                      <div className="callout">
                        {trustNetwork?.evaluation.score ?? 92}/100 ·{" "}
                        {backendConnected ? "Heuristic trust score" : "Demo trust score"}{" "}
                        <ArrowRight size={16} />
                      </div>
                    </button>
                  </Card>
                </div>
                <div className="pair">
                  <Timeline step={6} now={now} />
                  <Distribution
                    percentages={visibilityData?.distribution_percentages}
                    centerCount={String(fleetList.filter((f) => f.online).length)}
                  />
                </div>
              </>,
              <Detection
                voice={prefs[1]}
                toggle={(message) => toggle(1, message)}
                backendConnected={backendConnected}
                assignedVehicle={car}
                mode={detectionMode}
                onModeChange={setDetectionMode}
                onLiveFogAnalyzed={(fogResult, sourceLabel) => {
                  setVisibilityAnalysis({
                    has_analyzed_media: true,
                    source: "live_camera_analysis",
                    filename: sourceLabel,
                    is_calibrated_meters: false,
                    fog_severity: fogResult.fog_severity,
                    fog_score: fogResult.fog_score,
                    visibility_index: fogResult.visibility_index,
                    image_based_estimate: fogResult.image_based_estimate,
                    indicators: fogResult.indicators,
                    explanation: fogResult.explanation,
                    analyzed_at: new Date().toISOString(),
                  });
                }}
                onAnalyzed={(createdHazardId) => {
                  if (createdHazardId) setSelectedHazardId(createdHazardId);
                  Promise.all([
                    fogGuardApi.hazards(),
                    fogGuardApi.visibility(),
                    fogGuardApi.visibilityAnalyze(),
                    fogGuardApi.trustNetwork(createdHazardId || selectedHazardId || undefined),
                  ])
                    .then(([hz, v, va, tn]) => {
                      setHazardsList(hz.map(mapBackendHazardToUiEvent));
                      setVisibilityData(v);
                      setVisibilityAnalysis(va);
                      setTrustNetwork(tn);
                    })
                    .catch(() => {});
                }}
                onInspectHazard={(hazardId) => {
                  setSelectedHazardId(hazardId);
                  fogGuardApi.trustNetwork(hazardId).then(setTrustNetwork).catch(() => {});
                  go(3);
                }}
              />,
              <MapPanel {...mapProps} full />,
              <Trust
                now={now}
                vehicle={vehicle}
                hazardsList={hazardsList}
                fleetList={fleetList}
                trustNetwork={trustNetwork}
                backendConnected={backendConnected}
                selectedHazardId={selectedHazardId}
                onSelectHazardId={setSelectedHazardId}
                onRefreshBackend={(hid) => {
                  Promise.all([
                    fogGuardApi.hazards(),
                    fogGuardApi.trustNetwork(hid || selectedHazardId || undefined),
                  ])
                    .then(([hz, tn]) => {
                      setHazardsList(hz.map(mapBackendHazardToUiEvent));
                      setTrustNetwork(tn);
                    })
                    .catch(() => {});
                }}
              />,
              <Fleet select={vehicle} now={now} fleetList={fleetList} />,
              <Collision />,
              <Analytics visibilityData={visibilityData} visibilityAnalysis={visibilityAnalysis} />,
              <Events now={now} select={hazard} go={go} alerts reviewed={reviewed} hazardsList={hazardsList} />,
              <div className="pair">
                <Card title="Alert & System Preferences" icon={Bell}>
                  {preferences.map((p, i) => (
                    <button className="line" key={p} role="switch" aria-checked={prefs[i]} onClick={() => toggle(i)}>
                      {p}
                      <span className={"switch " + (prefs[i] ? "on" : "")} />
                    </button>
                  ))}
                </Card>
                <Card title="Account & Vehicle" icon={CarFront}>
                  <div className="inset">
                    Display name
                    <input aria-label="Display name" value={user} onChange={(e) => rename(e.target.value)} />
                    Assigned vehicle
                    <select aria-label="Assigned vehicle" value={car} onChange={(e) => assign(e.target.value)}>
                      {fleetList.map((f) => (
                        <option key={f.id}>{f.id}</option>
                      ))}
                    </select>
                    <button
                      className="link"
                      onClick={() => vehicle(Math.max(0, fleetList.findIndex((f) => f.id === car)))}
                    >
                      View vehicle profile <ArrowRight />
                    </button>
                  </div>
                </Card>
              </div>,
            ][page]
          }
        </div>
      </main>
      {dialog && (
        <div
          className="overlay modal"
          onMouseDown={(ev) => {
            if (ev.target === ev.currentTarget) open("");
          }}
        >
          <section ref={sheet} className="card sheet" role="dialog" aria-modal="true" aria-label={dialog}>
            <header>
              <h2>{dialog}</h2>
              <button onClick={() => open("")} aria-label="Close">
                <X />
              </button>
            </header>
            {dialog === "Search" ? (
              <>
                <input
                  aria-label="Search screens, hazards and vehicles"
                  placeholder="Search screens, hazards and vehicles"
                  value={q}
                  onChange={(ev) => search(ev.target.value)}
                />
                {results.map((r) => (
                  <button className="line" key={r.s} onClick={r.click}>
                    {r.s}
                  </button>
                ))}
                {!results.length && <p className="inset">No matches</p>}
              </>
            ) : dialog === "Account" ? (
              <>
                <Rows
                  data={{
                    Operator: user,
                    Vehicle: car,
                    Mode: backendConnected
                      ? "Backend Connected (Simulated telemetry)"
                      : "Simulation Mode (Fallback)",
                  }}
                />
                <button className="line" onClick={() => go(routes.indexOf("/settings"))}>
                  Account settings <ChevronRight />
                </button>
              </>
            ) : dialog === "Notifications" ? (
              <>
                {hazardsList.slice(0, 3).map((ev, i) => (
                  <button className="line" key={ev.id} onClick={() => hazard(i)}>
                    <ev.icon color={ev.color} />
                    <div>
                      {ev.name}
                      <small>{ev.location}</small>
                    </div>
                  </button>
                ))}
                <button className="line link" onClick={() => go(7)}>
                  View all notifications <ArrowRight />
                </button>
              </>
            ) : dialog === "Hazard details" ? (
              <>
                <Rows
                  data={{
                    "Hazard ID": e.id,
                    Category: e.name,
                    Source:
                      e.sourceType === "real_ai_detection"
                        ? "Real AI Detection (YOLOv8)"
                        : "Simulated vehicle report",
                    Location: `${e.location} (${e.locationStatus ?? "simulated"})`,
                    "Map position":
                      e.x !== null && e.y !== null
                        ? `${e.x.toFixed(1)}%, ${e.y.toFixed(1)}% (schematic)`
                        : "Not mapped (missing location)",
                    ...(e.sessionId ? { "Session / Track": `${e.sessionId} · Track #${e.trackingId ?? "—"}` } : {}),
                    "Reporting vehicle": (
                      <button
                        className="link"
                        onClick={() =>
                          vehicle(Math.max(0, fleetList.findIndex((f) => f.id === e.vehicle)))
                        }
                      >
                        {e.vehicle}
                      </button>
                    ),
                    "Corroborating vehicles":
                      e.corroboratingVehicles?.length
                        ? e.corroboratingVehicles.join(", ")
                        : "None",
                    "Duplicates / Conflicts": `${e.duplicateCount ?? 0} dup / ${e.conflictCount ?? 0} conflict`,
                    Detected: clock(now - e.age * 1000),
                    Confidence: e.confidence + "%",
                    "Trust score (heuristic)": e.trust + "/100",
                    Status: e.status,
                    Expiry: e.status === "Expired" ? "Expired" : clock(now + (900 - e.age) * 1000),
                  }}
                />
                {e.trustExplanation && <p className="inset text-xs">{e.trustExplanation}</p>}
                {page === 7 && (
                  <button
                    className="line link"
                    onClick={() => {
                      const nextReviewed = !reviewed.includes(e.id);
                      review((ids) =>
                        nextReviewed ? [...ids, e.id] : ids.filter((id) => id !== e.id),
                      );
                      if (backendConnected) {
                        fogGuardApi.updateAlertReview(e.id, nextReviewed).catch(() => {});
                      }
                    }}
                  >
                    <Check /> {reviewed.includes(e.id) ? "Mark as unreviewed" : "Mark as reviewed"}
                  </button>
                )}
                {backendConnected && (
                  <button
                    className="line link"
                    onClick={() => {
                      setSelectedHazardId(e.id);
                      fogGuardApi.trustNetwork(e.id).then(setTrustNetwork).catch(() => {});
                      go(3);
                    }}
                  >
                    Explore trust workflow <ArrowRight />
                  </button>
                )}
              </>
            ) : (
              <Rows
                data={{
                  Vehicle: v.id,
                  Connection: v.online ? "Connected" : "Offline",
                  Location: v.location,
                  Speed: v.speed + " km/h",
                  Exposure: fog[v.risk],
                  Risk: risks[v.risk],
                  "Last contact": clock(now - v.age * 1000),
                  Warning: v.notified ? "Delivered" : "None",
                  Telemetry: backendConnected ? "Backend (Simulated)" : "Simulated",
                }}
              />
            )}
          </section>
        </div>
      )}
    </div>
  );
}
