import ast
import json
import math
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Team Robotics | ROB-2 (Precalculus Advanced)",
    layout="wide",
)

TEAM_ID = "Team Robotics"
COURSE = "Precalculus"
PATHWAY_ID = "ROB-2"
DEFAULT_LEVEL = "Advanced"


def money(val) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def init_state() -> dict:
    return {
        "team_id": TEAM_ID,
        "course": COURSE,
        "pathway_id": PATHWAY_ID,
        "selected_level": DEFAULT_LEVEL,
        "snapshot_id": "SNAP-000",
        "state_version": 0,
        "simulation_date": "2026-12-31",
        "inputs": {
            "base_price": 120.00,
            "D0": 40,
            "staff_hours": 90.0,
            "hours_per_unit": 3.0,
            "component_unit_cost": 30.00,
            "defect_rate": 0.0,
        },
        "variable_lines": {
            "components_COGS": 30.00,
            "assembly_labor": 20.00,
            "packaging": 10.00,
            "warranty_consumables": 5.00,
        },
        "fixed_lines": {
            "workspace": 250.00,
            "software": 100.00,
            "equipment_maintenance": 150.00,
            "admin": 100.00,
        },
        "owner_contribution": 12000.00,
        "equipment_assets": 4000.00,
        "cash": 5000.00,
        "stock_units": 100,
        "retained_earnings": 0.00,
        "ledger": [],
        "processed_run_ids": [],
    }


def step_month(
    state: dict,
    run_id: str,
    sim_date: str,
    requested: int,
    ad_cost: float = 0.0,
    restock_units: int = 0,
    capacity_override=None,
):
    if run_id in state["processed_run_ids"]:
        return state, False, f"Duplicate run_id '{run_id}' rejected."

    inp = state["inputs"]
    price = money(inp["base_price"])
    comp_cost = money(inp["component_unit_cost"])
    state["variable_lines"]["components_COGS"] = float(comp_cost)

    if capacity_override is not None:
        capacity = int(capacity_override)
    else:
        capacity = math.floor(inp["staff_hours"] / inp["hours_per_unit"]) if inp["hours_per_unit"] > 0 else 0

    available_stock = int(state["stock_units"]) + int(restock_units)
    attempted = min(int(requested), capacity, available_stock)
    failed = math.floor(attempted * float(inp["defect_rate"]))
    sold = attempted - failed
    lost_demand = max(0, int(requested) - attempted)

    var_per_unit = sum(money(v) for v in state["variable_lines"].values())
    non_comp_var_per_unit = var_per_unit - comp_cost

    # Robotics rule: variable cost applies to ATTEMPTED units; component cash outflow occurs on RESTOCK
    total_var_expense = (var_per_unit * attempted).quantize(Decimal("0.01"))
    non_comp_var_cash = (non_comp_var_per_unit * attempted).quantize(Decimal("0.01"))
    restock_cash = (comp_cost * int(restock_units)).quantize(Decimal("0.01"))

    fixed_expense = sum(money(v) for v in state["fixed_lines"].values())
    marketing = money(ad_cost)
    revenue = (price * sold).quantize(Decimal("0.01"))
    total_expense = total_var_expense + fixed_expense + marketing
    profit = revenue - total_expense

    opening_cash = money(state["cash"])
    closing_cash = opening_cash + revenue - non_comp_var_cash - restock_cash - fixed_expense - marketing
    closing_stock = available_stock - attempted
    new_version = state["state_version"] + 1

    state["ledger"].append({
        "run_id": run_id,
        "version": new_version,
        "date": sim_date,
        "mode": "FIXTURE" if capacity_override is not None else "NORMAL",
        "requested": int(requested),
        "capacity": capacity,
        "attempted": attempted,
        "failed": failed,
        "sold": sold,
        "lost_demand": lost_demand,
        "revenue": float(revenue),
        "total_expense": float(total_expense),
        "profit": float(profit),
        "closing_cash": float(closing_cash),
        "closing_stock": closing_stock,
    })

    state["cash"] = float(closing_cash)
    state["stock_units"] = closing_stock
    state["retained_earnings"] = float(money(state["retained_earnings"]) + profit)
    state["state_version"] = new_version
    state["snapshot_id"] = f"SNAP-{new_version:03d}"
    state["simulation_date"] = sim_date
    state["processed_run_ids"].append(run_id)
    return state, True, f"Recorded {run_id} -> {state['snapshot_id']} (v{new_version})."


if "rob_state" not in st.session_state:
    st.session_state.rob_state = init_state()

state = st.session_state.rob_state

# --- Sidebar: Live Metrics & JSON Save/Restore ---
with st.sidebar:
    st.header("Team Robotics | ROB-2")
    st.caption(f"Course: **{state['course']}** | Level: **{state['selected_level']}**")
    st.metric("Snapshot", f"{state['snapshot_id']} (v{state['state_version']})")
    st.metric("Spendable Cash", f"${state['cash']:,.2f}")
    st.metric("Component Stock", f"{state['stock_units']} sets")

    st.divider()
    st.download_button(
        "Export Snapshot JSON",
        data=json.dumps(state, indent=2),
        file_name=f"team_robotics_{state['snapshot_id']}.json",
        mime="application/json",
    )
    uploaded = st.file_uploader("Restore Snapshot JSON", type=["json"])
    if uploaded is not None:
        try:
            data = json.loads(uploaded.read().decode("utf-8"))
            if data.get("team_id") != state["team_id"]:
                st.error("Rejected: wrong team_id.")
            elif int(data.get("state_version", -1)) < int(state["state_version"]):
                st.error("Rejected: stale snapshot version.")
            else:
                st.session_state.rob_state = data
                st.rerun()
        except Exception as exc:
            st.error(f"Invalid JSON file: {exc}")

    if st.button("Reset to Opening State"):
        st.session_state.rob_state = init_state()
        st.rerun()

# --- Main App ---
st.title("Robotics Kit & Repair Studio (ROB-2)")
st.caption("Career Venture Lab | Precalculus | Challenge Level: Advanced | Simulation Only")

tab_math, tab_sim, tab_ledger, tab_tests = st.tabs([
    "Precalculus Math (Advanced)",
    "Monthly Simulation",
    "Ledger & Balance Sheet",
    "Acceptance Tests",
])

# === TAB 1: Precalculus Math ===
with tab_math:
    level = st.selectbox(
        "Challenge Level (teacher approval required to change)",
        ["Foundation", "Applied", "Advanced"],
        index=["Foundation", "Applied", "Advanced"].index(state["selected_level"]),
    )
    state["selected_level"] = level

    p0 = float(state["inputs"]["base_price"])
    D0 = int(state["inputs"]["D0"])
    v = sum(state["variable_lines"].values())
    F = sum(state["fixed_lines"].values())
    cap = math.floor(state["inputs"]["staff_hours"] / state["inputs"]["hours_per_unit"])

    if level == "Foundation":
        st.subheader("Foundation: Rational Average Cost A(s)")
        st.latex(rf"C(s) = {F:.0f} + {v:.0f}s, \qquad A(s) = \frac{{{F:.0f}}}{{s}} + {v:.0f} \quad (0 < s \le {cap})")
        s_vals = list(range(1, max(2, cap + 1)))
        fig = go.Figure(go.Scatter(x=s_vals, y=[F / s + v for s in s_vals], mode="lines+markers", name="A(s)"))
        fig.add_hline(y=v, line_dash="dash", annotation_text=f"Horizontal Asymptote y = ${v:.0f}")
        fig.update_layout(xaxis_title="Completed Kits s", yaxis_title="Average Cost A(s) ($/kit)")
        st.plotly_chart(fig, use_container_width=True)

    elif level == "Applied":
        st.subheader("Applied: Function Composition & Capacity Breakpoint")
        slope = D0 / p0
        p_break = p0 * (2 - cap / D0)
        st.latex(
            rf"q(p) = \max\left(0, {2 * D0} - {slope:.5f}p\right), \quad "
            rf"s(p) = \min({cap}, q(p)), \quad \text{{Breakpoint }} p = \${p_break:.2f}"
        )
        prices = list(range(0, int(2 * p0) + 10, 10))
        profits = [
            p * min(cap, max(0.0, 2 * D0 - slope * p)) - (F + v * min(cap, max(0.0, 2 * D0 - slope * p)))
            for p in prices
        ]
        fig = go.Figure(go.Scatter(x=prices, y=profits, mode="lines+markers", name="Profit P(p)"))
        fig.add_hline(y=0, line_dash="dot")
        fig.add_vline(x=p_break, line_dash="dash", annotation_text=f"Capacity Cap p = ${p_break:.0f}")
        fig.update_layout(xaxis_title="Price p ($/kit)", yaxis_title="Monthly Profit ($)")
        st.plotly_chart(fig, use_container_width=True)

    else:
        st.subheader("Advanced: Seasonal Trigonometric Demand Extension")
        st.latex(
            rf"D(t) = {D0}\left(1 + 0.20\sin\left(\frac{{2\pi(t-1)}}{{12}}\right)\right), \qquad "
            rf"S_{{\text{{realized}}}}(t) = \min\left({cap},\ \lfloor D(t) \rfloor\right)"
        )
        months = list(range(1, 13))
        demand = [D0 * (1.0 + 0.20 * math.sin(2 * math.pi * (t - 1) / 12)) for t in months]
        realized = [min(cap, math.floor(d)) for d in demand]
        lost = [max(0, math.floor(d) - s) for d, s in zip(demand, realized)]

        fig = go.Figure([
            go.Scatter(x=months, y=demand, mode="lines+markers", name="Unclipped Demand D(t)"),
            go.Bar(x=months, y=realized, name=f"Realized Sales (Cap = {cap})", opacity=0.65),
        ])
        fig.add_hline(y=cap, line_dash="dash", annotation_text=f"Capacity Limit = {cap} kits")
        fig.update_layout(xaxis_title="Month Index t (1..12)", yaxis_title="Kits / Month")
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(
            pd.DataFrame({
                "Month t": months,
                "D(t) (continuous)": [round(d, 2) for d in demand],
                "Realized Sales": realized,
                "Lost Demand": lost,
            }),
            use_container_width=True,
        )

# === TAB 2: Monthly Simulation ===
with tab_sim:
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Operating Controls**")
        state["inputs"]["base_price"] = st.number_input("Base Price ($/kit)", min_value=1.0, value=float(state["inputs"]["base_price"]), step=5.0)
        state["inputs"]["staff_hours"] = st.number_input("Staff Hours / Month", min_value=0.0, value=float(state["inputs"]["staff_hours"]), step=5.0)
        state["inputs"]["hours_per_unit"] = st.number_input("Hours / Kit", min_value=0.5, value=float(state["inputs"]["hours_per_unit"]), step=0.5)
        state["inputs"]["component_unit_cost"] = st.number_input("Component Cost ($/set)", min_value=0.0, value=float(state["inputs"]["component_unit_cost"]), step=1.5)
        state["inputs"]["defect_rate"] = st.slider("Defect Rate", 0.0, 1.0, float(state["inputs"]["defect_rate"]), 0.01)

    with c2:
        st.markdown("**Advance One Month**")
        run_id = st.text_input("Unique Run ID", value=f"RUN-{state['state_version'] + 1:03d}")
        default_date = f"2027-{state['state_version'] + 1:02d}-28" if state["state_version"] < 12 else "2027-12-31"
        sim_date = st.text_input("Period End Date", value=default_date)
        req = st.number_input("Requested Demand (kits)", min_value=0, value=int(state["inputs"]["D0"]), step=1)
        restock = st.number_input("Restock Units (cash outflow now)", min_value=0, value=0, step=10)
        ad_cost = st.number_input("Approved Ad Cost ($)", min_value=0.0, value=0.0, step=25.0)

        if st.button("Approve & Advance Month", type="primary"):
            state, ok, msg = step_month(state, run_id.strip(), sim_date.strip(), int(req), float(ad_cost), int(restock))
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

# === TAB 3: Ledger & Balance Sheet ===
with tab_ledger:
    if state["ledger"]:
        df_led = pd.DataFrame(state["ledger"])
        st.dataframe(df_led, use_container_width=True)
        st.download_button("Export Ledger CSV", data=df_led.to_csv(index=False), file_name="team_robotics_ledger.csv", mime="text/csv")
    else:
        st.info("No months simulated yet.")

    inv_val = state["stock_units"] * state["inputs"]["component_unit_cost"]
    assets = state["cash"] + inv_val + state["equipment_assets"]
    equity = state["owner_contribution"] + state["retained_earnings"]
    b1, b2, b3 = st.columns(3)
    b1.metric("Total Assets", f"${assets:,.2f}")
    b2.metric("Owner Equity + Retained Earnings", f"${equity:,.2f}")
    b3.metric("Difference", f"${(assets - equity):,.2f}")

# === TAB 4: Acceptance Tests ===
with tab_tests:
    if st.button("Verify 3-Month Fixture & Low-Stock Edge Case"):
        s = init_state()
        for m, req, cap_ov, ad in [("2027-01", 40, 30, 0.0), ("2027-02", 44, 30, 100.0), ("2027-03", 36, 22, 0.0)]:
            s, _, _ = step_month(s, f"FIX-{m}", f"{m}-28", req, ad_cost=ad, capacity_override=cap_ov)
        st.dataframe(pd.DataFrame(s["ledger"])[["date", "sold", "revenue", "total_expense", "profit", "closing_cash", "closing_stock"]], use_container_width=True)

        s_low = init_state()
        s_low["stock_units"] = 10
        s_low, _, _ = step_month(s_low, "LOW-STOCK", "2027-01-31", requested=40)
        low_row = s_low["ledger"][-1]

        if s["cash"] == 10070.0 and s["stock_units"] == 18 and low_row["profit"] == -50.0 and low_row["closing_stock"] == 0:
            st.success("PASS: 3-month fixture ($10,070 cash, 18 stock) and low-stock test (-$50 profit, 0 stock) verified.")
        else:
            st.error("FAIL: Mismatch in acceptance check.")
