"""Retro-futuristic styling for the native Streamlit dashboard."""
from src.dashboard_art import signal_art

CSS = """
<style>
:root {
  --station-bg:#101a14; --station-panel:#16241b; --station-raised:#1c2d21;
  --station-line:#344a38; --station-soft:#293c2e; --station-ink:#e8e9d1;
  --station-muted:#a3b29c; --station-dim:#81947a; --station-lime:#c8f18b;
  --station-amber:#e4bf73; --station-mono:Consolas,"Cascadia Code",monospace;
}
[data-testid="stAppViewContainer"], [data-testid="stMain"] { background:var(--station-bg); }
[data-testid="stHeader"] { background:rgba(16,26,20,.96); }
[data-testid="stDecoration"], [data-testid="stToolbarActions"], [data-testid="stMainMenu"] { display:none; }
[data-testid="stToolbar"] { background:transparent; }
[data-testid="stMainBlockContainer"] { max-width:1600px; padding-top:2.8rem; padding-bottom:3rem; }
[data-testid="stSidebar"] { background:#142119; border-right:1px solid var(--station-line); }
[data-testid="stSidebarContent"] { padding-top:1.5rem; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap:.65rem; }
[data-testid="stSidebar"] hr { border-color:var(--station-line); }
.station-brand { display:flex; align-items:center; gap:12px; color:var(--station-ink); }
.station-brand .mark { color:var(--station-lime); font-size:32px; line-height:1; }
.station-brand strong { display:block; font:700 17px/1.2 var(--station-mono); letter-spacing:-.06em; }
.station-brand small { display:block; color:var(--station-dim); font:600 9px/1.5 var(--station-mono); letter-spacing:.15em; }
.station-mast { display:flex; align-items:center; justify-content:space-between; gap:12px;
  border-bottom:1px solid var(--station-line); padding:0 0 14px; margin-bottom:4px; }
.station-status, .station-eyebrow, .station-label, .station-detail, .station-art-caption {
  font:600 10px/1.4 var(--station-mono); letter-spacing:.11em; text-transform:uppercase;
}
.station-status { color:var(--station-lime); border:1px solid var(--station-line); border-radius:4px; padding:6px 9px; white-space:nowrap; }
.station-status:before { content:"●"; margin-right:7px; text-shadow:0 0 9px #a8ef73; }
.station-hero { position:relative; isolation:isolate; display:grid; grid-template-columns:1.12fr .88fr;
  align-items:center; gap:18px; overflow:hidden; min-height:250px; padding:20px 24px;
  border:1px solid #496044; border-radius:9px; background:linear-gradient(110deg,#1c2e20,#18271b); }
.station-hero:before { content:""; position:absolute; inset:0; z-index:-1; opacity:.16; pointer-events:none;
  background-image:linear-gradient(#567149 1px,transparent 1px),linear-gradient(90deg,#567149 1px,transparent 1px);
  background-size:30px 30px; mask-image:linear-gradient(90deg,transparent 10%,#000 85%); }
.station-eyebrow { color:#a6d47c; letter-spacing:.15em; }
.station-hero h1 { font-family:"Segoe UI",Arial,sans-serif !important; color:var(--station-ink) !important;
  font-size:clamp(2.7rem,5.1vw,5.6rem) !important; font-weight:750 !important; letter-spacing:-.075em !important;
  line-height:1.02 !important; margin:12px 0 !important; padding:0 !important; }
.station-hero h1 span { color:var(--station-lime); }
.station-hero p { font:400 clamp(15px,1.2vw,19px)/1.5 "Segoe UI",Arial,sans-serif;
  color:var(--station-muted); margin:0; max-width:540px; }
.station-hero-copy { padding:8px 4px; }
.station-art { position:relative; min-width:0; border:1px solid #3d543a; border-radius:5px; background:#132017b0; overflow:hidden; }
.station-art:before,.station-art:after { content:""; position:absolute; width:11px; height:11px; pointer-events:none; }
.station-art:before { top:0; left:0; border-top:2px solid #92c965; border-left:2px solid #92c965; }
.station-art:after { bottom:0; right:0; border-bottom:2px solid #92c965; border-right:2px solid #92c965; }
.station-art-caption { display:flex; justify-content:space-between; color:var(--station-dim); padding:7px 10px; font-size:9px; }
.station-art-caption:first-child { border-bottom:1px solid var(--station-soft); }
.station-art-caption:last-child { border-top:1px solid var(--station-soft); }
.station-signal { height:clamp(130px,15vw,210px); background-position:center; background-repeat:no-repeat; background-size:contain; }
.station-section { display:flex; justify-content:space-between; align-items:baseline; gap:10px; margin:8px 0 0; }
.station-section strong { color:var(--station-ink); font-size:21px; letter-spacing:-.04em; }
.station-section .station-eyebrow { margin-right:8px; }
.station-dataset { color:var(--station-dim); font:600 10px var(--station-mono); overflow-wrap:anywhere; }
.station-stats { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; }
.station-stat { position:relative; overflow:hidden; background:var(--station-panel); border:1px solid var(--station-line);
  border-radius:7px; padding:13px 15px; min-width:0; }
.station-stat:after { content:""; position:absolute; right:0; top:0; width:20px; border-top:2px solid #6c8958; }
.station-label { color:var(--station-muted); }
.station-value { color:var(--station-ink); font:700 clamp(1.5rem,2.6vw,2.7rem)/1.2 "Segoe UI",Arial,sans-serif;
  font-variant-numeric:tabular-nums; letter-spacing:-.06em; overflow-wrap:anywhere; margin:3px 0; }
.station-detail { color:var(--station-dim); font-size:9px; letter-spacing:.04em; }
[data-testid="stTabs"] [role="tablist"] { gap:6px; border-bottom:1px solid var(--station-line); }
[data-testid="stTabs"] [role="tab"] { padding:10px 13px; color:var(--station-muted); border-radius:5px 5px 0 0; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { color:var(--station-lime); background:var(--station-raised); }
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background:var(--station-lime); }
[data-testid="stExpander"],[data-testid="stForm"],[data-testid="stVerticalBlockBorderWrapper"] > div {
  border-color:var(--station-line) !important; border-radius:7px !important; }
[data-testid="stExpander"],[data-testid="stForm"] { background:var(--station-panel); }
[data-testid="stBaseButton-primary"] { background:var(--station-lime); color:#172315; border-color:var(--station-lime); font-weight:700; border-radius:5px; }
[data-testid="stBaseButton-secondary"],[data-testid="stFileUploaderDropzone"] {
  background:var(--station-raised); border:1px solid var(--station-line); border-radius:5px; }
[data-baseweb="select"] > div,[data-baseweb="input"],[data-baseweb="textarea"] {
  background:#142119 !important; border-color:var(--station-line) !important; border-radius:5px !important; }
[data-testid="stDataFrame"] { border:1px solid var(--station-line); border-radius:6px; overflow:hidden; }
.station-kicker { color:var(--station-dim); font:600 10px/1.4 var(--station-mono); letter-spacing:.12em;
  text-transform:uppercase; margin:4px 0 0; }
.section-note { color:var(--station-muted); font-size:.92rem; margin:0 0 10px; }
@media(max-width:850px) {
  .station-hero { grid-template-columns:1fr; padding:18px; gap:12px; }
  .station-signal { height:140px; }
}
@media(max-width:600px) {
  .station-stats { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .station-status { font-size:8px; }
  .station-section { flex-wrap:wrap; }
  [data-testid="stMainBlockContainer"] { padding-left:1rem; padding-right:1rem; }
}
</style>
"""
CSS += '<style>.station-signal { background-image:url("data:image/svg+xml;base64,' + signal_art() + '"); }</style>'
