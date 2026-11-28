import json
import streamlit.components.v1 as components


def render_interactive_campus(
    snapshot: dict,
    visible_states: list[str],
    selected_zone: str | None = None,
    height: int = 640,
):
    payload = json.dumps(
        {
            "snapshot": snapshot,
            "visible_states": visible_states,
            "selected_zone": selected_zone,
        }
    )
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <style>
        * {{
          box-sizing: border-box;
        }}
        body {{
          margin: 0;
          background: #090e1a;
          color: #e2e8f0;
          font-family: Inter, system-ui, -apple-system, sans-serif;
          overflow: hidden;
        }}
        .stage {{
          position: relative;
          width: 100%;
          height: {height}px;
          border: 1px solid rgba(148, 163, 184, 0.24);
          border-radius: 12px;
          overflow: hidden;
          background: #131c2e;
        }}
        canvas {{
          width: 100%;
          height: 100%;
          display: block;
          cursor: grab;
        }}
        canvas:active {{
          cursor: grabbing;
        }}
        .top-bar {{
          position: absolute;
          top: 10px;
          left: 12px;
          right: 12px;
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 10px;
          pointer-events: none;
          flex-wrap: wrap;
          z-index: 10;
        }}
        .pill {{
          pointer-events: auto;
          background: rgba(15, 23, 42, 0.92);
          border: 1px solid rgba(148, 163, 184, 0.28);
          border-radius: 8px;
          padding: 6px 12px;
          font-size: 12px;
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
          color: #f1f5f9;
        }}
        .cam-btns {{
          pointer-events: auto;
          display: flex;
          gap: 6px;
        }}
        .cam-btns button {{
          background: rgba(15, 23, 42, 0.94);
          color: #e2e8f0;
          border: 1px solid rgba(148, 163, 184, 0.32);
          border-radius: 7px;
          padding: 5px 10px;
          font-size: 12px;
          font-weight: 600;
          cursor: pointer;
        }}
        .cam-btns button:hover {{
          border-color: #60a5fa;
          color: #ffffff;
        }}
        .inspector {{
          position: absolute;
          bottom: 14px;
          left: 12px;
          max-width: 410px;
          max-height: 170px;
          overflow-y: auto;
          background: rgba(15, 23, 42, 0.95);
          border: 1px solid rgba(96, 165, 250, 0.38);
          border-radius: 10px;
          padding: 10px 13px;
          font-size: 12px;
          line-height: 1.45;
          box-shadow: 0 10px 25px rgba(0, 0, 0, 0.5);
          z-index: 10;
        }}
        .inspector-title {{
          font-weight: 700;
          color: #ffffff;
          margin-bottom: 4px;
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 8px;
        }}
        .muted {{
          color: #94a3b8;
          font-size: 11px;
        }}
      </style>
    </head>
    <body>
      <div class="stage">
        <div class="top-bar">
          <div class="pill" id="status-pill"></div>
          <div class="cam-btns">
            <button id="zoom-in" title="Zoom In">+</button>
            <button id="zoom-out" title="Zoom Out">-</button>
            <button id="reset-view" title="Reset Zoom & Pan">Reset View</button>
          </div>
        </div>
        <canvas id="campus" width="{snapshot['w']}" height="{snapshot['h']}"></canvas>
        <div class="inspector" id="inspector"></div>
      </div>

      <script>
        const cfg = {payload};
        const snap = cfg.snapshot;
        const visibleSet = new Set(cfg.visible_states || ["S", "E", "I", "R", "V"]);
        let activeZoneKey = cfg.selected_zone || null;
        let selectedStudent = null;

        const canvas = document.getElementById("campus");
        const ctx = canvas.getContext("2d");
        const inspector = document.getElementById("inspector");
        const statusPill = document.getElementById("status-pill");

        let userZoom = 1.0;
        let panX = 0.0;
        let panY = 0.0;
        let isDragging = false;
        let dragStart = {{ x: 0, y: 0 }};
        let movedDist = 0;

        const SKINS = ["#f5d4b8", "#e0b28e", "#ba8662", "#96684a"];
        const HAIRS = ["#1e1816", "#2d201a", "#463226", "#141418", "#5a3c28"];

        const collegeColorMap = {{}};
        for (const [k, z] of Object.entries(snap.zones)) {{
          if (z.kind === "college") collegeColorMap[k] = z.color;
        }}

        function getFitTransform() {{
          const fitScale = Math.min(canvas.width / snap.w, canvas.height / snap.h);
          const totalScale = fitScale * userZoom;
          const offsetX = (canvas.width - snap.w * fitScale) / 2 + panX;
          const offsetY = (canvas.height - snap.h * fitScale) / 2 + panY;
          return {{ totalScale, offsetX, offsetY }};
        }}

        statusPill.textContent = `USeP OBRERO · Day ${{snap.day}}/90 (${{snap.weekday}}) · ${{snap.clock}} · ${{snap.phase_name}} · On Campus: ${{snap.agents.length}}`;

        function screenToWorld(clientX, clientY) {{
          const rect = canvas.getBoundingClientRect();
          const cx = (clientX - rect.left) * (canvas.width / rect.width);
          const cy = (clientY - rect.top) * (canvas.height / rect.height);
          const {{ totalScale, offsetX, offsetY }} = getFitTransform();
          return {{
            x: (cx - offsetX) / totalScale,
            y: (cy - offsetY) / totalScale,
          }};
        }}

        function renderInspector() {{
          if (selectedStudent) {{
            const s = selectedStudent;
            inspector.innerHTML = `
              <div class="inspector-title">
                <span>Student #${{s.id}} · ${{s.college}} (Year ${{s.year}})</span>
                <span class="muted">${{s.dorm ? "Dorm Resident" : "Commuter"}}</span>
              </div>
              <div>Disease State: <b style="color:${{snap.state_colors[s.state]}}">${{s.state_name}} (${{s.state}})</b>${{s.days_left !== null ? ` · ${{s.days_left}}d remaining` : ""}}</div>
              <div>Current Zone: <b>${{s.zone}}</b>${{s.isolating ? " · Isolated at Clinic" : s.quar ? " · Quarantined" : ""}}</div>
              <div>Source: ${{s.infected_by !== null ? `Infected by #${{s.infected_by}} (Day ${{s.infected_day}})` : "Initial / Uninfected"}} · Secondary cases: <b>${{s.secondary}}</b></div>
            `;
            return;
          }}
          if (activeZoneKey && snap.zone_stats && snap.zone_stats[activeZoneKey]) {{
            const z = snap.zone_stats[activeZoneKey];
            const riskText = z.zone_risk !== null && z.zone_risk !== undefined ? `${{z.zone_risk}}x` : "N/A";
            const evLines = z.recent_events && z.recent_events.length
              ? z.recent_events.slice(-3).map(e => `• D${{e.day}} ${{e.clock}} — ${{e.event_type}} (#${{e.person_id}}, ${{e.new_state}})`).join("<br/>")
              : "No recorded events at this location yet.";
            inspector.innerHTML = `
              <div class="inspector-title">
                <span>${{z.name}} (${{z.key}})</span>
                <span class="muted">Zone Risk: ${{riskText}}</span>
              </div>
              <div>Students Present: <b>${{z.present}}</b> · Recorded Infections Here: <b>${{z.recorded_infections}}</b></div>
              <div style="margin-top:3px;">
                <span style="color:#2e86de"><b>S:</b> ${{z.S}}</span> ·
                <span style="color:#f39c12"><b>E:</b> ${{z.E}}</span> ·
                <span style="color:#e74c3c"><b>I:</b> ${{z.I}}</span> ·
                <span style="color:#27ae60"><b>R:</b> ${{z.R}}</span> ·
                <span style="color:#8e44ad"><b>V:</b> ${{z.V}}</span>
              </div>
              <div class="muted" style="margin-top:5px;">${{evLines}}</div>
            `;
            return;
          }}
          inspector.innerHTML = `
            <div class="inspector-title">
              <span>Campus Selection Inspector</span>
              <span class="muted">Click a building or student</span>
            </div>
            <div class="muted">Drag canvas to pan · Scroll wheel or +/- to zoom · Click any college, Oval, Library, Canteen, Clinic, Dorm, or student agent.</div>
          `;
        }}

        function segDist(px, py, ax, ay, bx, by) {{
          const dx = bx - ax;
          const dy = by - ay;
          const len2 = dx * dx + dy * dy || 1;
          const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2));
          return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
        }}

        function drawTreesAndLamps(spokes) {{
          let seed = 7;
          const rand = () => {{
            seed = (seed * 1664525 + 1013904223) % 4294967296;
            return seed / 4294967296;
          }};
          const buildings = Object.values(snap.zones).filter(z => z.kind !== "oval");
          const trees = [];
          for (let attempt = 0; attempt < 1500 && trees.length < 44; attempt++) {{
            const x = 28 + rand() * (snap.w - 56);
            const y = 66 + rand() * (snap.h - 122);
            if (buildings.some(z => x >= z.x - 32 && x <= z.x + z.w + 32 && y >= z.y - 36 && y <= z.y + z.h + 36)) continue;
            if (((x - snap.cx) / 262) ** 2 + ((y - snap.cy) / 144) ** 2 < 1) continue;
            if (spokes.some(([ax, ay, bx, by]) => segDist(x, y, ax, ay, bx, by) < 34)) continue;
            if (trees.some(([tx, ty]) => Math.hypot(x - tx, y - ty) < 42)) continue;
            trees.push([x, y]);
          }}
          for (const [tx, ty] of trees) {{
            ctx.fillStyle = "rgba(58, 95, 44, 0.55)";
            ctx.beginPath();
            ctx.arc(tx + 4, ty + 6, 15, 0, Math.PI * 2);
            ctx.fill();

            ctx.fillStyle = "#467c36";
            ctx.beginPath();
            ctx.arc(tx, ty, 15, 0, Math.PI * 2);
            ctx.fill();

            ctx.fillStyle = "#64a04c";
            ctx.beginPath();
            ctx.arc(tx - 3, ty - 3, 9, 0, Math.PI * 2);
            ctx.fill();
          }}

          for (let i = 0; i < 18; i++) {{
            const a = (i * 2 * Math.PI) / 18;
            const lx = snap.cx + 246 * Math.cos(a);
            const ly = snap.cy + 127 * Math.sin(a);
            ctx.fillStyle = "#fff0aa";
            ctx.beginPath();
            ctx.arc(lx, ly, 4, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = "#5a5a5a";
            ctx.lineWidth = 1;
            ctx.stroke();
          }}
        }}

        function drawBuildingDetail(z) {{
          const {{ x, y, w, h, kind, color, label }} = z;
          ctx.fillStyle = "rgba(88, 130, 70, 0.65)";
          ctx.beginPath();
          ctx.roundRect(x + 6, y + 8, w + 4, h + 4, 8);
          ctx.fill();

          ctx.fillStyle = "#cec0a8";
          ctx.beginPath();
          ctx.roundRect(x - 5, y - 5, w + 10, h + 10, 8);
          ctx.fill();

          const floorMap = {{
            college: "#cedbe9",
            library: "#e2d4be",
            canteen: "#eedab4",
            clinic: "#e2f0f8",
            dorm: "#e8d0c4",
          }};
          ctx.fillStyle = floorMap[kind] || "#e5e7eb";
          ctx.beginPath();
          ctx.roundRect(x, y, w, h, 5);
          ctx.fill();

          if (kind === "college") {{
            ctx.fillStyle = "#fafafa";
            ctx.fillRect(x + 28, y + 10, w - 56, 4);
            ctx.fillStyle = "#a88c6c";
            for (let r = 0; r < 2; r++) {{
              for (let c = 0; c < 4; c++) {{
                ctx.fillRect(x + 15 + c * 30, y + 34 + r * 24, 18, 10);
              }}
            }}
          }} else if (kind === "library") {{
            ctx.fillStyle = "#78563e";
            for (let r = 0; r < 2; r++) {{
              for (let c = 0; c < 5; c++) {{
                ctx.fillRect(x + 10 + c * 23, y + 11 + r * 11, 16, 7);
              }}
            }}
          }} else if (kind === "canteen") {{
            ctx.fillStyle = "#825a3c";
            ctx.fillRect(x + 8, y + 10, w - 16, 6);
            ctx.fillStyle = "#be966e";
            for (let c = 0; c < 4; c++) {{
              ctx.fillRect(x + 14 + c * 27, y + 26, 16, 12);
            }}
          }} else if (kind === "clinic") {{
            for (let r = 0; r < 2; r++) {{
              for (let c = 0; c < 2; c++) {{
                ctx.fillStyle = "#5fa5e1";
                ctx.fillRect(x + 10 + c * 32, y + 24 + r * 32, 24, 14);
                ctx.fillStyle = "#ffffff";
                ctx.fillRect(x + 10 + c * 32, y + 24 + r * 32, 6, 14);
              }}
            }}
            ctx.fillStyle = "#ffffff";
            ctx.fillRect(x + w - 22, y + 10, 14, 14);
            ctx.fillStyle = "#dc2d2d";
            ctx.fillRect(x + w - 17, y + 12, 4, 10);
            ctx.fillRect(x + w - 20, y + 15, 10, 4);
          }} else if (kind === "dorm") {{
            for (let r = 0; r < 2; r++) {{
              for (let c = 0; c < 2; c++) {{
                ctx.fillStyle = "#786496";
                ctx.fillRect(x + 10 + c * 34, y + 20 + r * 36, 26, 15);
                ctx.fillStyle = "#ffffff";
                ctx.fillRect(x + 10 + c * 34, y + 20 + r * 36, 7, 15);
              }}
            }}
          }}

          ctx.fillStyle = color;
          ctx.fillRect(x, y, w, 8);
          ctx.strokeStyle = activeZoneKey === z.key ? "#38bdf8" : "#faf5eb";
          ctx.lineWidth = activeZoneKey === z.key ? 3.5 : 2.5;
          ctx.strokeRect(x, y, w, h);

          ctx.font = "bold 11px Inter, sans-serif";
          const tw = ctx.measureText(label).width + 14;
          ctx.fillStyle = kind === "clinic" ? "#b92a2a" : "#232a34";
          ctx.beginPath();
          ctx.roundRect(x + w / 2 - tw / 2, y - 22, tw, 17, 4);
          ctx.fill();
          ctx.fillStyle = "#ffffff";
          ctx.textAlign = "center";
          ctx.fillText(label, x + w / 2, y - 10);
        }}

        function drawStudentCharacter(a) {{
          const ix = a.x;
          const iy = a.y;
          const st = a.state;
          const shirt = collegeColorMap[a.college] || "#3498db";
          const skin = SKINS[a.id % SKINS.length];
          const hair = HAIRS[a.id % HAIRS.length];

          if (st === "I") {{
            ctx.fillStyle = "rgba(231, 76, 60, 0.22)";
            ctx.beginPath();
            ctx.arc(ix, iy - 4, 15, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = "rgba(231, 76, 60, 0.65)";
            ctx.lineWidth = 1;
            ctx.stroke();
          }}

          ctx.fillStyle = "rgba(0, 0, 0, 0.28)";
          ctx.beginPath();
          ctx.ellipse(ix, iy + 6, 6, 2.5, 0, 0, Math.PI * 2);
          ctx.fill();

          if (st !== "S") {{
            ctx.strokeStyle = snap.state_colors[st] || "#ffffff";
            ctx.lineWidth = 1.2;
            ctx.beginPath();
            ctx.ellipse(ix, iy + 5, 8.5, 4, 0, 0, Math.PI * 2);
            ctx.stroke();
          }}

          const stride = ((a.id % 5) - 2) * 0.8;
          ctx.strokeStyle = "#282e3c";
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(ix - 2, iy + 2);
          ctx.lineTo(ix - 2 - stride, iy + 7);
          ctx.moveTo(ix + 2, iy + 2);
          ctx.lineTo(ix + 2 + stride, iy + 7);
          ctx.stroke();

          ctx.fillStyle = "#1e293b";
          ctx.fillRect(ix - 6, iy - 6, 3, 7);
          ctx.fillStyle = shirt;
          ctx.beginPath();
          ctx.roundRect(ix - 4, iy - 7, 8, 9, 2.5);
          ctx.fill();

          ctx.fillStyle = skin;
          ctx.beginPath();
          ctx.arc(ix, iy - 10, 3.2, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = hair;
          ctx.beginPath();
          ctx.arc(ix, iy - 12, 3.6, Math.PI, Math.PI * 2);
          ctx.fill();

          if (st === "I") {{
            ctx.fillStyle = "#e74c3c";
            ctx.beginPath();
            ctx.roundRect(ix - 6, iy - 27, 12, 11, 3);
            ctx.fill();
            ctx.strokeStyle = "#ffffff";
            ctx.lineWidth = 1;
            ctx.stroke();
            ctx.fillStyle = "#ffffff";
            ctx.font = "bold 9px Inter, sans-serif";
            ctx.textAlign = "center";
            ctx.fillText("I", ix, iy - 18);
          }} else if (st !== "S") {{
            ctx.fillStyle = snap.state_colors[st];
            ctx.beginPath();
            ctx.arc(ix, iy - 19, 3, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = "#ffffff";
            ctx.lineWidth = 1;
            ctx.stroke();
          }}

          if (selectedStudent && selectedStudent.id === a.id) {{
            ctx.strokeStyle = "#facc15";
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(ix, iy - 4, 14, 0, Math.PI * 2);
            ctx.stroke();
          }}
        }}

        function draw() {{
          ctx.save();
          ctx.setTransform(1, 0, 0, 1, 0, 0);
          ctx.fillStyle = "#0b1120";
          ctx.fillRect(0, 0, canvas.width, canvas.height);

          const {{ totalScale, offsetX, offsetY }} = getFitTransform();
          ctx.translate(offsetX, offsetY);
          ctx.scale(totalScale, totalScale);

          ctx.fillStyle = "#76a85c";
          ctx.fillRect(0, 0, snap.w, snap.h);
          ctx.fillStyle = "#484e56";
          ctx.fillRect(0, 0, snap.w, 40);
          ctx.fillRect(0, snap.h - 32, snap.w, 32);

          const spokes = [];
          for (const z of Object.values(snap.zones)) {{
            if (z.kind === "oval") continue;
            spokes.push([z.x + z.w / 2, z.y + z.h / 2, snap.cx, snap.cy]);
          }}
          spokes.push([30, 400, snap.cx, snap.cy]);

          ctx.lineCap = "round";
          ctx.strokeStyle = "#beb09a";
          ctx.lineWidth = 20;
          for (const [ax, ay, bx, by] of spokes) {{
            ctx.beginPath();
            ctx.moveTo(ax, ay);
            ctx.lineTo(bx, by);
            ctx.stroke();
          }}
          ctx.strokeStyle = "#ded2be";
          ctx.lineWidth = 14;
          for (const [ax, ay, bx, by] of spokes) {{
            ctx.beginPath();
            ctx.moveTo(ax, ay);
            ctx.lineTo(bx, by);
            ctx.stroke();
          }}

          drawTreesAndLamps(spokes);

          ctx.fillStyle = "#ded2be";
          ctx.beginPath();
          ctx.ellipse(snap.cx, snap.cy, 232, 114, 0, 0, Math.PI * 2);
          ctx.fill();

          ctx.fillStyle = "#b05846";
          ctx.beginPath();
          ctx.ellipse(snap.cx, snap.cy, 212, 98, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.strokeStyle = activeZoneKey === "OVAL" ? "#38bdf8" : "#f8fafc";
          ctx.lineWidth = activeZoneKey === "OVAL" ? 4 : 2;
          ctx.stroke();

          ctx.strokeStyle = "rgba(236, 214, 200, 0.7)";
          ctx.lineWidth = 1;
          for (const [rx, ry] of [[202, 90], [192, 82]]) {{
            ctx.beginPath();
            ctx.ellipse(snap.cx, snap.cy, rx, ry, 0, 0, Math.PI * 2);
            ctx.stroke();
          }}

          ctx.fillStyle = "#549646";
          ctx.beginPath();
          ctx.ellipse(snap.cx, snap.cy, 168, 62, 0, 0, Math.PI * 2);
          ctx.fill();

          ctx.strokeStyle = "rgba(240, 246, 240, 0.85)";
          ctx.lineWidth = 1.8;
          ctx.strokeRect(snap.cx - 98, snap.cy - 36, 196, 72);
          ctx.beginPath();
          ctx.moveTo(snap.cx, snap.cy - 36);
          ctx.lineTo(snap.cx, snap.cy + 36);
          ctx.moveTo(snap.cx - 98, snap.cy - 14);
          ctx.lineTo(snap.cx - 76, snap.cy - 14);
          ctx.lineTo(snap.cx - 76, snap.cy + 14);
          ctx.lineTo(snap.cx - 98, snap.cy + 14);
          ctx.moveTo(snap.cx + 98, snap.cy - 14);
          ctx.lineTo(snap.cx + 76, snap.cy - 14);
          ctx.lineTo(snap.cx + 76, snap.cy + 14);
          ctx.lineTo(snap.cx + 98, snap.cy + 14);
          ctx.stroke();

          ctx.beginPath();
          ctx.arc(snap.cx, snap.cy, 16, 0, Math.PI * 2);
          ctx.stroke();

          ctx.fillStyle = "#232a34";
          ctx.beginPath();
          ctx.roundRect(snap.cx - 38, snap.cy - 58, 76, 17, 4);
          ctx.fill();
          ctx.fillStyle = "#ffffff";
          ctx.font = "bold 11px Inter, sans-serif";
          ctx.textAlign = "center";
          ctx.fillText("BIG OVAL", snap.cx, snap.cy - 46);

          for (const [key, z] of Object.entries(snap.zones)) {{
            if (key === "OVAL") continue;
            drawBuildingDetail(z);

            const zs = snap.zone_stats && snap.zone_stats[key];
            if (zs && zs.present > 0) {{
              const tagText = zs.I > 0 ? `${{zs.present}} std · ${{zs.I}} inf` : `${{zs.present}} std`;
              ctx.fillStyle = zs.I > 0 ? "rgba(185, 28, 28, 0.92)" : "rgba(30, 36, 44, 0.88)";
              ctx.beginPath();
              ctx.roundRect(z.x + z.w / 2 - 42, z.y + z.h + 4, 84, 16, 5);
              ctx.fill();
              ctx.fillStyle = "#ffffff";
              ctx.font = "bold 10px Inter, sans-serif";
              ctx.fillText(tagText, z.x + z.w / 2, z.y + z.h + 15);
            }}
          }}

          const ovalStats = snap.zone_stats && snap.zone_stats["OVAL"];
          if (ovalStats && ovalStats.present > 0) {{
            const oText = ovalStats.I > 0 ? `${{ovalStats.present}} std · ${{ovalStats.I}} inf` : `${{ovalStats.present}} std`;
            ctx.fillStyle = ovalStats.I > 0 ? "rgba(185, 28, 28, 0.92)" : "rgba(30, 36, 44, 0.88)";
            ctx.beginPath();
            ctx.roundRect(snap.cx - 44, snap.cy + 41, 88, 16, 5);
            ctx.fill();
            ctx.fillStyle = "#ffffff";
            ctx.font = "bold 10px Inter, sans-serif";
            ctx.fillText(oText, snap.cx, snap.cy + 52);
          }}

          const filteredAgents = snap.agents
            .filter(a => visibleSet.has(a.state))
            .sort((a, b) => a.y - b.y);
          for (const a of filteredAgents) {{
            drawStudentCharacter(a);
          }}

          if (snap.frac > 0.80) {{
            ctx.fillStyle = `rgba(30, 40, 100, ${{(snap.frac - 0.80) * 1.4}})`;
            ctx.fillRect(0, 0, snap.w, snap.h);
          }}

          ctx.restore();
        }}

        canvas.addEventListener("mousedown", (e) => {{
          isDragging = true;
          movedDist = 0;
          dragStart = {{ x: e.clientX - panX, y: e.clientY - panY }};
        }});

        window.addEventListener("mousemove", (e) => {{
          if (!isDragging) return;
          const nx = e.clientX - dragStart.x;
          const ny = e.clientY - dragStart.y;
          movedDist += Math.hypot(nx - panX, ny - panY);
          panX = nx;
          panY = ny;
          draw();
        }});

        window.addEventListener("mouseup", () => {{
          isDragging = false;
        }});

        canvas.addEventListener("wheel", (e) => {{
          e.preventDefault();
          const factor = e.deltaY < 0 ? 1.12 : 0.89;
          userZoom = Math.max(0.65, Math.min(3.0, userZoom * factor));
          draw();
        }}, {{ passive: false }});

        document.getElementById("zoom-in").addEventListener("click", () => {{
          userZoom = Math.min(3.0, userZoom * 1.15);
          draw();
        }});
        document.getElementById("zoom-out").addEventListener("click", () => {{
          userZoom = Math.max(0.65, userZoom * 0.85);
          draw();
        }});
        document.getElementById("reset-view").addEventListener("click", () => {{
          userZoom = 1.0;
          panX = 0.0;
          panY = 0.0;
          selectedStudent = null;
          activeZoneKey = null;
          renderInspector();
          draw();
        }});

        canvas.addEventListener("click", (e) => {{
          if (movedDist > 6) return;
          const pt = screenToWorld(e.clientX, e.clientY);

          let hitStudent = null;
          let bestD = 12;
          for (const a of snap.agents) {{
            if (!visibleSet.has(a.state)) continue;
            const d = Math.hypot(a.x - pt.x, a.y - 4 - pt.y);
            if (d < bestD) {{
              bestD = d;
              hitStudent = a;
            }}
          }}

          if (hitStudent) {{
            selectedStudent = hitStudent;
            renderInspector();
            draw();
            return;
          }}

          selectedStudent = null;
          let hitZone = null;
          for (const [key, z] of Object.entries(snap.zones)) {{
            if (key === "OVAL") continue;
            if (pt.x >= z.x && pt.x <= z.x + z.w && pt.y >= z.y && pt.y <= z.y + z.h) {{
              hitZone = key;
              break;
            }}
          }}
          if (!hitZone) {{
            const dx = (pt.x - snap.cx) / 212;
            const dy = (pt.y - snap.cy) / 98;
            if (dx * dx + dy * dy <= 1.0) hitZone = "OVAL";
          }}
          activeZoneKey = hitZone;
          renderInspector();
          draw();
        }});

        renderInspector();
        draw();
      </script>
    </body>
    </html>
    """
    components.html(html, height=height + 8, scrolling=False)
