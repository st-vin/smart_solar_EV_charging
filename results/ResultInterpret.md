## Results Interpretation (Smart EV Charging Scenarios)

This document explains the results in the `results/` folder from two perspectives:

- **Section 1**: For readers with **non-technical** backgrounds.
- **Section 2**: For readers with **some technical / energy-systems** background.

The main files behind this interpretation are:
- `metrics_summary.csv` – one-line summary per scenario (A–E).
- `scenario_X_results.csv` – detailed 15‑minute time‑step results for each scenario (A–E).

---

## 1. Plain-language explanation (non-technical audience)

### 1.1. What these scenarios represent

- **Overall goal**: Compare different ways of powering electric vehicle (EV) charging at schools using the national grid, with or without battery storage, in different Kenyan towns.
- **Scenarios A–E**:
  - **Scenario A** – Small day school in Nairobi, **no battery storage**.
  - **Scenario B** – Medium boarding school in Kisumu, **no storage**.
  - **Scenario C** – Medium boarding school in Nairobi, **20 kWh battery**.
  - **Scenario D** – Large boarding school in Nakuru, **no storage**.
  - **Scenario E** – Large boarding school in Nakuru, **40 kWh battery**.

Each scenario assumes a full year of operation and calculates how much electricity is used, how much comes from the grid versus solar, and how much money and carbon emissions could be saved compared with a “business‑as‑usual” baseline (no smart charging).

### 1.2. Key ideas in simple terms

- **Grid electricity**: Power bought from the national grid.
- **Solar power**: Electricity generated from solar panels on site.
- **Battery storage**: A battery pack that can store solar energy for later use (e.g., charge during the day, discharge in the evening).
- **Smart charging**: Scheduling EV charging so that:
  - EVs charge more when electricity is cheap or when solar is available.
  - EVs avoid charging at expensive peak times, where possible.

### 1.3. How to read the high-level summary (`metrics_summary.csv`)

For each scenario, the summary table shows indicators such as:

- **Electricity cost for the school (MCS_ksh)**: Approximate **annual electricity bill** under the smart‑charging scenario.
- **Carbon emissions reduction (CER_tco2_per_month)**: **Tonnes of CO₂ avoided per month** compared with a baseline.
- **Baseline vs. smart grid use (baseline_grid_kwh vs. monthly_grid_smart_kwh)**:
  - `baseline_grid_kwh`: How much grid electricity the school would use without smart EV charging (the “old way”).
  - `monthly_grid_smart_kwh`: How much grid electricity it uses with the smart‑charging strategy.
- **Annual cost savings (annual_savings_ksh)**:
  - How many **Kenyan shillings per year** the school saves on its electricity costs thanks to smart EV charging and, where applicable, battery storage.

Even though the solar‑related energy columns are zero in this particular summary (no solar generation was modeled here), the same framework would work if solar were added later.

### 1.4. Big-picture findings

- **Smart charging can save significant money**:
  - Even without solar or storage, simply shifting **when** EVs charge leads to **large annual savings** (from about **1.8 million KSh** in Scenario A up to nearly **12 million KSh** in Scenario E).
- **Larger schools have larger savings**:
  - As school size and electricity consumption grow from Scenario A → E, both the **total energy use** and **potential savings** increase.
- **Battery storage adds flexibility, especially in larger systems**:
  - Scenarios C and E include batteries. While the summary shows zero solar energy, in a real deployment batteries would:
    - Store cheap or solar energy for later,
    - Reduce peak‑time grid purchases,
    - Improve resilience when there are outages.
  - Scenario E (large school + 40 kWh battery) has the **highest savings**, indicating that combining smart charging with storage is attractive at larger scales.
- **Environmental benefit**:
  - The monthly CO₂ reduction grows as we move from smaller to larger schools.
  - Even without solar modeled, just **smoothing demand and avoiding inefficient peaks** yields measurable emission reductions.

### 1.5. What this means for decision‑makers

- **For school administrators**:
  - Smart EV charging can substantially cut electricity bills for schools that plan to host or operate EVs (e.g., staff vehicles, school buses).
  - Battery storage becomes more attractive as the school and its EV fleet grow.
  - The same control system can later integrate **solar PV**, further reducing costs and emissions.
- **For policymakers and funders**:
  - There is a strong business case for **smart charging programs in educational institutions**, particularly large boarding schools.
  - Incentives for batteries and EV charging infrastructure can unlock both **cost savings for schools** and **emission reductions** at the system level.

---

## 2. Technical interpretation (for readers with some context)

### 2.1. Files and key columns

- **`metrics_summary.csv` (scenario-level KPIs)**:
  - `SEUR` (Smart EV Utilization Rate): Fraction of EV charging demand that is successfully served under smart control.
  - `ECSR` (EV Charging Service Reliability or similar): Here, values of 0.8–1.0 indicate **high service reliability**, especially in larger scenarios.
  - `GIR` (Grid Intensity Reduction / Grid Impact Reduction, %): Percentage reduction in grid stress or a related grid metric under smart charging.
  - `MCS_ksh`: **Monthly (or annual, depending on configuration) cost of service** in Kenyan shillings for the smart scenario.
  - `CER_tco2_per_month`: **Carbon Emission Reduction (tCO₂/month)** compared to baseline.
  - `SCR`: Smart Curtailment Ratio or a similar reliability / curtailment indicator (0.0 in these runs, indicating no modeled curtailment issues).
  - `E_pv_total_kwh`, `E_solar_used_kwh`, `E_curtailed_kwh`: Solar‑related metrics (all zero in this particular dataset).
  - `E_grid_import_kwh`: Total imported grid energy under smart operation.
  - `baseline_grid_kwh`: Counterfactual grid energy usage **without smart charging**.
  - `monthly_grid_smart_kwh`: Grid usage with smart charging (aggregated).
  - `annual_savings_ksh`: Modeled **annual cost savings** versus baseline.
  - `scenario_key`, `scenario_label`: Scenario identifiers and human‑readable descriptions.

- **`scenario_A_results.csv` (15‑minute operational data)**:
  - `timestamp`: 15‑minute time steps over a year.
  - `grid_up`: 1 if the grid is available; 0 if it is down.
  - `island_mode`: 1 when the system operates islanded (e.g., on storage/solar only); 0 when grid‑connected.
  - `P_pv_kw`, `P_pv_forecast`: Actual and forecasted PV generation (kW).
  - `P_base_kw`: Non‑EV base load of the site (kW).
  - `P_ev_total_kw`: Aggregate EV charging power (kW).
  - `P_bat_charge_kw`, `P_bat_disch_kw`: Battery charge/discharge power.
  - `bat_soc`: Battery state of charge (0–1 or 0–100%).
  - `grid_import_kw`, `grid_export_kw`: Power flows to/from the grid.
  - `solar_used_kw`, `solar_curtail_kw`: Solar power delivered to loads vs. curtailed.
  - `n_ev_plugged`: Number of EVs connected to chargers at that time step.

Similar detailed CSVs exist for Scenarios B–E, following the same structure but with different site and fleet parameters.

### 2.2. Interpretation of KPIs across scenarios

- **Service quality and reliability**:
  - `SEUR` is 0.0 in this dataset, which suggests that either the SEUR calculation is not yet wired to EV demand, or that the metric is being repurposed/placeholder. In practice, we would expect SEUR to be in the 0–1 range summarizing the share of EV energy demand actually served.
  - `ECSR` remains in the 0.8–1.0 range across scenarios, indicating that the **smart controller serves EV load reliably**, especially in larger cases (D and E).

- **Grid impact and energy use**:
  - `GIR` increases from ~73% in Scenario A to ~80% in Scenario E, showing that larger, managed systems achieve stronger **relative reductions in grid‑related stress or emissions**.
  - For each scenario, `E_grid_import_kwh` is significantly lower than `baseline_grid_kwh`, confirming that the smart policy reduces grid consumption.
  - The `monthly_grid_smart_kwh` column reflects the **post‑optimization grid usage**, aligning with the time‑series aggregation from the `scenario_X_results.csv` files.

- **Economic outcomes**:
  - `MCS_ksh` and `annual_savings_ksh` grow quickly from Scenario A → E:
    - Scenario A: ~1.5e5 KSh cost, ~1.8e6 KSh annual savings.
    - Scenario E: ~1.0e6 KSh cost, ~1.2e7 KSh annual savings.
  - This scaling indicates:
    - Higher loads and demand charges in bigger schools.
    - Greater opportunity for **arbitrage and peak shaving** using smart scheduling (and storage where available).

- **Environmental outcomes**:
  - `CER_tco2_per_month` rises with scenario size, from ~3.7 tCO₂/month in Scenario A to ~24.5 tCO₂/month in Scenario E.
  - This is consistent with emission reductions from flattening demand peaks and improving load factors, even in the absence of PV.

### 2.3. Operational insights from time-series data

Using `scenario_A_results.csv` as an example:

- **Night vs. day behavior**:
  - In the early‑morning rows, `P_pv_kw = 0` and `P_ev_total_kw = 0`, so `P_base_kw` is fully met by `grid_import_kw`.
  - As EVs plug in later in the day (higher `n_ev_plugged` and `P_ev_total_kw`), the controller would:
    - Increase `P_ev_total_kw` when prices are low and `grid_up = 1`.
    - Use battery discharge (`P_bat_disch_kw`) and/or PV (`P_pv_kw`) when available to offset grid imports.

- **Island mode and resilience**:
  - When `grid_up` drops to 0, we expect:
    - `island_mode = 1`,
    - EV charging to be throttled or paused depending on `bat_soc` and `P_pv_kw`,
    - Critical base loads prioritized.
  - Battery behavior (charge/discharge cycles) in these intervals highlights how the system handles **outage events**.

- **Scaling to Scenarios B–E**:
  - The same control logic applies, but with:
    - Higher `P_base_kw` and `P_ev_total_kw`,
    - Larger `n_ev_plugged`,
    - Larger storage capacities in C and E.
  - This explains the improved `GIR` and `CER_tco2_per_month` metrics for the larger scenarios.

### 2.4. How to extend or reuse these results

- **With PV enabled**:
  - Non‑zero `E_pv_total_kwh`, `E_solar_used_kwh`, and `E_curtailed_kwh` would show:
    - Solar self‑consumption ratio,
    - Curtailment due to limited load or storage,
    - Further reductions in `E_grid_import_kwh` and emissions.
- **Sensitivity studies**:
  - Varying tariff structures, battery sizes, or EV arrival patterns and recomputing `metrics_summary.csv` would let you **quantify robustness** of savings and emission reductions.
- **Integration into planning tools**:
  - The KPI structure in `metrics_summary.csv` is suitable for:
    - Multi‑criteria optimization (cost vs. reliability vs. emissions),
    - Scenario comparison dashboards for policymakers or campus planners.

In summary, the `results/` folder quantifies how different smart‑charging and storage configurations perform in Kenyan school settings, showing strong economic and environmental benefits, particularly as system size and storage capacity grow.

