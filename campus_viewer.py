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
        }}
        .pill {{
          pointer-events: auto;
          background: rgba(15, 23, 42, 0.90);
          border: 1px solid rgba(148, 163, 184, 0.25);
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
          background: rgba(15, 23, 42, 0.92);
          color: #e2e8f0;
          border: 1px solid rgba(148, 163, 184, 0.3);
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
          bottom: 12px;
          left: 12px;
          max-width: 390px;
          background: rgba(15, 23, 42, 0.94);
          border: 1px solid rgba(96, 165, 250, 0.35);
          border-radius: 10px;
          padding: 10px 13px;
          font-size: 12px;
          line-height: 1.45;
          box-shadow: 0 10px 25px rgba(0, 0, 0, 0.5);
        }}
        .inspector-title {{
          font-weight: 700;
          color: #ffffff;
          margin-bottom: 4px;
          display: flex;
          justify-content: space-between;
          align-items: center;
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
            <button id="zoom-out" title="Zoom Out">−</button>
            <button id="reset-view" title="Reset Zoom & Pan">Reset View</button>
          </div>
        </div>
        <canvas id="campus" width="{snapshot['w']}" height="{snapshot['h']}"></canvas>
        <div class="inspector" id="inspector">
          <div class="inspector-title">
            <span>Campus Selection Inspector</span>
            <span class="muted">Click a building or student</span>
          </div>
          <div class="muted">Drag canvas to pan · Scroll wheel or +/- to zoom · Click any college, Oval, Library, Canteen, Clinic, Dorm, or student agent.</div>
        </div>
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

        let scale = 1.0;
        let panX = 0.0;
        let panY = 0.0;
        let isDragging = false;
        let dragStart = {{ x: 0, y: 0 }};
        let movedDist = 0;

        statusPill.textContent = `USeP OBRERO · Day ${{snap.day}}/90 (${{snap.weekday}}) · ${{snap.clock}} · ${{snap.phase_name}} · On Campus: ${{snap.agents.length}}`;

        function screenToWorld(clientX, clientY) {{
          const rect = canvas.getBoundingClientRect();
          const cx = (clientX - rect.left) * (canvas.width / rect.width);
          const cy = (clientY - rect.top) * (canvas.height / rect.height);
          return {{
            x: (cx - panX) / scale,
            y: (cy - panY) / scale,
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
          if (activeZoneKey && snap.zone_stats[activeZoneKey]) {{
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

        function draw() {{
          ctx.save();
          ctx.setTransform(1, 0, 0, 1, 0, 0);
          ctx.fillStyle = "#16241b";
          ctx.fillRect(0, 0, canvas.width, canvas.height);

          ctx.translate(panX, panY);
          ctx.scale(scale, scale);

          // Campus ground & roads
          ctx.fillStyle = "#5c8d52";
          ctx.fillRect(0, 0, snap.w, snap.h);
          ctx.fillStyle = "#334155";
          ctx.fillRect(0, 0, snap.w, 36);
          ctx.fillRect(0, snap.h - 30, snap.w, 30);

          // Walkways to Big Oval
          ctx.strokeStyle = "#cbd5e1";
          ctx.lineWidth = 10;
          for (const z of Object.values(snap.zones)) {{
            if (z.kind === "oval") continue;
            ctx.beginPath();
            ctx.moveTo(z.x + z.w / 2, z.y + z.h / 2);
            ctx.lineTo(snap.cx, snap.cy);
            ctx.stroke();
          }}

          // Big Oval
          const oval = snap.zones["OVAL"];
          ctx.fillStyle = "#7c3f34";
          ctx.beginPath();
          ctx.ellipse(snap.cx, snap.cy, 210, 96, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.strokeStyle = activeZoneKey === "OVAL" ? "#60a5fa" : "#f8fafc";
          ctx.lineWidth = activeZoneKey === "OVAL" ? 4 : 2;
          ctx.stroke();

          ctx.fillStyle = "#3f7d44";
          ctx.beginPath();
          ctx.ellipse(snap.cx, snap.cy, 165, 62, 0, 0, Math.PI * 2);
          ctx.fill();

          ctx.fillStyle = "#ffffff";
          ctx.font = "bold 12px Inter, sans-serif";
          ctx.textAlign = "center";
          ctx.fillText("BIG OVAL", snap.cx, snap.cy - 32);
          ctx.fillText("MAIN GATE", 56, 446);

          // Buildings & Colleges
          for (const [key, z] of Object.entries(snap.zones)) {{
            if (key === "OVAL") continue;
            ctx.fillStyle = "rgba(15, 23, 42, 0.35)";
            ctx.fillRect(z.x + 5, z.y + 6, z.w, z.h);

            ctx.fillStyle = "#e2e8f0";
            ctx.fillRect(z.x, z.y, z.w, z.h);

            ctx.fillStyle = z.color;
            ctx.fillRect(z.x, z.y, z.w, 9);

            ctx.strokeStyle = activeZoneKey === key ? "#60a5fa" : "#0f172a";
            ctx.lineWidth = activeZoneKey === key ? 3.5 : 1.5;
            ctx.strokeRect(z.x, z.y, z.w, z.h);

            ctx.fillStyle = "#0f172a";
            ctx.font = "bold 12px Inter, sans-serif";
            ctx.fillText(z.label, z.x + z.w / 2, z.y + z.h / 2 + 6);
          }}

          // Animated student agents filtered by selected disease states
          for (const a of snap.agents) {{
            if (!visibleSet.has(a.state)) continue;
            if (a.state === "I") {{
              ctx.fillStyle = "rgba(231, 76, 60, 0.24)";
              ctx.beginPath();
              ctx.arc(a.x, a.y, 11, 0, Math.PI * 2);
              ctx.fill();
            }}
            ctx.fillStyle = snap.state_colors[a.state] || "#38bdf8";
            ctx.beginPath();
            ctx.arc(a.x, a.y, a.state === "I" ? 5.2 : 4.0, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = (selectedStudent && selectedStudent.id === a.id) ? "#facc15" : "#ffffff";
            ctx.lineWidth = (selectedStudent && selectedStudent.id === a.id) ? 2.2 : 1.0;
            ctx.stroke();
          }}

          if (snap.frac > 0.80) {{
            ctx.fillStyle = `rgba(15, 23, 42, ${{(snap.frac - 0.80) * 1.6}})`;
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
          scale = Math.max(0.65, Math.min(3.0, scale * factor));
          draw();
        }}, {{ passive: false }});

        document.getElementById("zoom-in").addEventListener("click", () => {{
          scale = Math.min(3.0, scale * 1.15);
          draw();
        }});
        document.getElementById("zoom-out").addEventListener("click", () => {{
          scale = Math.max(0.65, scale * 0.85);
          draw();
        }});
        document.getElementById("reset-view").addEventListener("click", () => {{
          scale = 1.0;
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
          let bestD = 11;
          for (const a of snap.agents) {{
            if (!visibleSet.has(a.state)) continue;
            const d = Math.hypot(a.x - pt.x, a.y - pt.y);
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
            const dx = (pt.x - snap.cx) / 210;
            const dy = (pt.y - snap.cy) / 96;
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
