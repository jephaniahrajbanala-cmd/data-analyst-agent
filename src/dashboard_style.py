"""Static dashboard styling."""
CSS = """
<style>
[data-testid="stAppViewContainer"] { background: #f5f7fb; }
[data-testid="stHeader"] { background: rgba(245,247,251,.92); }
[data-testid="stSidebar"] { background: #eaf0f7; border-right: 1px solid #d6dfeb; }
[data-testid="stMainBlockContainer"] { max-width: 1450px; padding-top: 2.1rem; }
.hero { position: relative; overflow: hidden; border-radius: 22px; padding: 30px 34px;
 color: #f8fafc; background: radial-gradient(ellipse at 95% 10%, #285d72 0%, transparent 42%),
 linear-gradient(115deg, #14243c 5%, #203653 65%, #173b4c 100%);
 border: 1px solid #314961; box-shadow: 0 10px 26px #20365320; margin-bottom: 20px; }
.hero:after { content: ""; position:absolute; inset:0; pointer-events:none; opacity:.13;
 background-image: linear-gradient(#b7e7ee 1px, transparent 1px), linear-gradient(90deg,#b7e7ee 1px,transparent 1px);
 background-size: 32px 32px; mask-image: linear-gradient(90deg,transparent 40%,black); }
.hero .eyebrow { color:#5eead4; font-size:.73rem; font-weight:750; letter-spacing:.18em; }
.hero h1 { color:#fff; font-size:clamp(2rem,4vw,3.3rem); letter-spacing:-.055em; line-height:1.1; margin:9px 0 10px; }
.hero p { color:#cbd9e7; margin:0; font-size:1rem; max-width:720px; }
.stats { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin: 0 0 14px; }
.stat { background:white; border:1px solid #dce4ef; border-radius:15px; padding:16px 18px; box-shadow:0 2px 6px #17243b08; }
.stat .label { color:#52647c; font-size:.75rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; }
.stat .value { color:#17243b; font-size:1.65rem; line-height:1.4; font-weight:750; letter-spacing:-.04em; }
.stat .detail { color:#64748b; font-size:.76rem; }
.section-note { color:#52647c; font-size:.92rem; margin:0 0 14px; }
[data-testid="stTabs"] [role="tablist"] { gap: 12px; border-bottom: 1px solid #d5dfeb; }
[data-testid="stTabs"] [role="tab"] { padding: 12px 15px; font-weight:650; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { color:#0f766e; }
[data-testid="stExpander"], [data-testid="stForm"] { background:#fff; border:1px solid #dce4ef; border-radius:14px; }
[data-testid="stBaseButton-primary"] { border-radius:10px; font-weight:650; }
@media(max-width:700px) { .stats { grid-template-columns:repeat(2,minmax(0,1fr)); } .hero { padding:22px; } }
</style>
"""
