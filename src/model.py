from gurobipy import *
import os
from data_loader import get_solar_po, get_fixed_load_data, get_caps, get_curtailable_load, \
    get_flex_gm_ts, read_irrigation_area, get_rainfall_daily
from utils import get_cap_cost
from results_processing import results_retrieval, process_results


def create_energy_model(args, project_name, irrigation_area_m2):
    print(f"Model {project_name} building and solving")

    T = args.num_hour_simulation
    trange = range(T)

    # loading time series.
    solar_po = get_solar_po(args, project_name)
    hh_fixed_load = get_fixed_load_data(args, project_name, 'hh')
    biz_fixed_load = get_fixed_load_data(args, project_name, 'biz')
    gm_fixed_load = get_fixed_load_data(args, project_name, 'gm')
    # optional
    curtailable_load = get_curtailable_load(args, project_name)
    input_caps = get_caps(args, project_name)
    if args.flex_gm_sce:
        gm_flex_daily_load = get_flex_gm_ts(args, project_name)
    # irrigation_area_m2 = read_irrigation_area(args, project_name)
    rainfall_daily_mm = get_rainfall_daily(args, project_name)

    # Retrieve capital prices for solar, battery, and diesel generators
    solar_cap_cost, battery_la_cap_cost_kwh, battery_inverter_cap_cost_kw, diesel_cap_cost_kw = get_cap_cost(args)

    # create the model
    m = Model(f"{project_name}_model")

    # Initialize capacity variables
    solar_cap = m.addVar(obj=solar_cap_cost, name='solar_cap')
    diesel_cap = m.addVar(obj=diesel_cap_cost_kw, name='diesel_cap')
    diesel_binary = m.addVar(vtype=GRB.BINARY, name='diesel_cap_binary')
    battery_la_cap_kwh = m.addVar(obj=battery_la_cap_cost_kwh, name='batt_la_energy_cap')
    battery_la_cap_kw = m.addVar(obj=battery_inverter_cap_cost_kw, name='batt_la_power_cap')

    # constraints for technology availability
    if not args.solar_ava:
        m.addConstr(solar_cap == 0)
    if not args.battery_la_ava:
        m.addConstr(battery_la_cap_kwh == 0)
    if not args.diesel_ava:
        m.addConstr(diesel_cap == 0)
    else:
        m.addConstr(diesel_cap - args.diesel_min_cap * diesel_binary >= 0)
        m.addConstr(diesel_cap * (1 - diesel_binary) == 0)
        if args.diesel_vali_cond:
            m.addConstr(diesel_binary == 1)

    # with input capacity constriants
    motor_limit_cap = input_caps[4]
    m.addConstr(battery_la_cap_kw + diesel_cap >= motor_limit_cap)

    # Handle fixed generation capacities
    if args.fixed_gen_caps:
        m.addConstr(solar_cap == input_caps[0])
        m.addConstr(battery_la_cap_kwh == input_caps[1])
        m.addConstr(battery_la_cap_kw == input_caps[2])
        m.addConstr(diesel_cap == input_caps[3])

    # battery capacity constraints
    m.addConstr(battery_la_cap_kwh * (1 - args.battery_la_min_soc) * float(args.battery_la_p2e_ratio_range[0]) <=
                battery_la_cap_kw)
    m.addConstr(battery_la_cap_kwh * (1 - args.battery_la_min_soc) * float(args.battery_la_p2e_ratio_range[1]) >=
                battery_la_cap_kw)
    m.update()

    # Initialize time-series variables
    solar_util = m.addVars(trange, name='solar_util')
    battery_la_charge = m.addVars(trange, name='batt_la_charge')
    battery_la_discharge = m.addVars(trange, obj=args.nominal_discharge_cost_kwh, name='batt_la_discharge')
    battery_la_level = m.addVars(trange, name='batt_la_level')
    diesel_kwh_fuel_cost = args.diesel_cost_liter * args.liter_per_kwh / args.diesel_eff
    diesel_gen = m.addVars(trange, obj=diesel_kwh_fuel_cost, name="diesel_gen")

    supply_deficit = m.addVars(trange, obj=args.deficit_penalty, name='supply_deficit')
    supply_deficit_binary = m.addVars(trange, vtype=GRB.BINARY, name='supply_deficit_binary', obj=0.1)
    curtailed_loads = m.addVars(trange, name='curtailed_loads')

    # create commercial loads
    hh_load = m.addVars(trange, name='hh_load')
    biz_load = m.addVars(trange, name='biz_load')
    gm_load = m.addVars(trange, name='gm_load')
    irri_load = m.addVars(trange, obj=args.irrigation_nominal_cost, name='irri_load')
    irri_binary = m.addVars(trange, vtype=GRB.BINARY, name="irri_binary")
    m.update()

    # Add time-series Constraints
    for j in trange:
        # hh and biz load fixed
        m.addConstr(hh_load[j] == hh_fixed_load[j])
        m.addConstr(biz_load[j] == biz_fixed_load[j])

        # solar and diesel generation constraint
        m.addConstr(diesel_gen[j] <= diesel_cap)
        m.addConstr(solar_util[j] <= solar_cap * round(solar_po[j], 4))

        # Energy Balance
        m.addConstr(solar_util[j] + diesel_gen[j] - battery_la_charge[j] + battery_la_discharge[j] ==
                    hh_load[j] + biz_load[j] + gm_load[j] + irri_load[j] -
                    curtailed_loads[j] - supply_deficit[j])

        # curtailable load from those customers with high demand events.
        m.addConstr(curtailable_load[j] - curtailed_loads[j] == 0)

        # Battery operation constraints
        m.addConstr(args.battery_la_eff * battery_la_charge[j] - battery_la_cap_kw <= 0)
        m.addConstr(battery_la_discharge[j] / args.battery_la_eff - battery_la_cap_kw <= 0)
        m.addConstr(battery_la_level[j] - battery_la_cap_kwh <= 0)
        m.addConstr(battery_la_level[j] - battery_la_cap_kwh * args.battery_la_min_soc >= 0)

        # Battery control
        if j == 0:
            m.addConstr(battery_la_discharge[j] / args.battery_la_eff -
                        args.battery_la_eff * battery_la_charge[j] == battery_la_level[T - 1] - battery_la_level[j])
        else:
            m.addConstr(battery_la_discharge[j] / args.battery_la_eff -
                        args.battery_la_eff * battery_la_charge[j] == battery_la_level[j - 1] - battery_la_level[j])

        if args.supply_deficit_sce:
            # quadratic, think to change;
            # binary is introduced to control the deficit time series. If only energy considered,
            # the deficit binary should be removed.
            m.addConstr(supply_deficit[j] <= (hh_load[j] + biz_load[j] + gm_load[j] +
                                              irri_load[j] - curtailed_loads[j]) * supply_deficit_binary[j])
            m.addConstr(supply_deficit[j] >= 0)

    m.update()

    # allowed flexible grinding mill load or not
    if args.flex_gm_sce:
        # Commercial load constraint / initialize variables for each commercial load
        gm_nums = int(gm_flex_daily_load.shape[0])
        for gm_no in range(gm_nums):
            gm_load_single = m.addVars(trange, name=f'gm_load_{gm_no}')
            # for each gm, the daily sum and the daily max is limited
            for d in range(int(T / 24)):
                gm_load_single_daily = quicksum(gm_load_single[j] for j in range(d * 24, (d + 1) * 24))
                m.addConstr(gm_load_single_daily == gm_flex_daily_load[gm_no, d, 0])
                for hour in range(24):
                    m.addConstr(gm_load_single[d * 24 + hour] <= gm_flex_daily_load[gm_no, d, 1])
        m.update()
        for j in trange:
            gm_load_sums = quicksum(m.getVarByName(f'gm_load_{gm_no}[{j}]') for gm_no in range(gm_nums))
            m.addConstr(gm_load[j] == gm_load_sums)
    else:
        for j in trange:
            m.addConstr(gm_load[j] == gm_fixed_load[j])
    m.update()

    # allowed flexible irrigation load or not
    if args.flex_irri_sce:
        day_range = range(int(T / 24))
        ground_water_level_mm = m.addVars(day_range, obj=args.nominal_water_level, name='ground_water_level_mm')
        ground_water_charge_mm = m.addVars(day_range, name='ground_water_charge_mm')
        ground_water_discharge_mm = m.addVars(day_range, obj=args.nominal_water_discharge,
                                              name='ground_water_discharge_mm')
        m.update()

        m.addConstr(ground_water_level_mm[args.first_season_start] == 0)
        m.addConstr(ground_water_level_mm[args.second_season_start] == 0)
        for d in list(range(args.first_season_start, args.first_season_end + 1)) + \
                 list(range(args.second_season_start, args.second_season_end + 1)):
            # no irrigation hours
            m.addConstr(quicksum(irri_load[k] for k in [x + d * 24 for x in args.no_irrigation_hours]) == 0)
            if irrigation_area_m2 > 0:
                irrigation_daily_mm = quicksum(irri_load[k] for k in range((d * 24), ((d + 1) * 24))) / \
                                    args.irrigation_kwh_p_kg / irrigation_area_m2
                m.addConstr(rainfall_daily_mm[d] + irrigation_daily_mm + ground_water_discharge_mm[d] >=
                            args.water_demand_kg_m2_day + ground_water_charge_mm[d])
                m.addConstr(ground_water_level_mm[d + 1] == ground_water_level_mm[d] +
                            ground_water_charge_mm[d] - ground_water_discharge_mm[d])
                m.addConstr(ground_water_level_mm[d + 1] <= (args.water_account_days - 1) * args.water_demand_kg_m2_day)
                m.addConstr(ground_water_discharge_mm[d] <= args.water_demand_kg_m2_day)
            else:
                irrigation_daily_mm = 0
                m.addConstr(quicksum(irri_load[k] for k in range((d * 24), ((d + 1) * 24))) == 0)
                m.addConstr(ground_water_level_mm[d] == 0)
                m.addConstr(ground_water_charge_mm[d] == 0)
                m.addConstr(ground_water_discharge_mm[d] == 0)

        for d in list(range(args.first_season_end + 1, args.second_season_start)) + \
                 list(range(args.second_season_end + 1, 365)):
            # irrigation_daily_mm = quicksum(irri_load[k] for k in range((d * 24), ((d + 1) * 24))) / \
            #                     args.irrigation_kwh_p_kg / irrigation_area_m2
            irrigation_daily_mm = 0
            m.addConstr(quicksum(irri_load[k] for k in range((d * 24), ((d + 1) * 24))) == 0)
            m.addConstr(ground_water_level_mm[d] == 0)
            m.addConstr(ground_water_charge_mm[d] == 0)
            m.addConstr(ground_water_discharge_mm[d] == 0)

        m.update()

        # the minimum irrigation power constraint
        for j in trange:
            m.addConstr(irri_load[j] >= float(args.irrigation_minimum_power) * irri_binary[j])
            m.addConstr(irri_load[j] <= (irrigation_area_m2/5e3*2) * irri_binary[j])
                        # float(args.irrigation_maximum_power) * irri_binary[j])

    else:
        for j in trange:
            m.addConstr(irri_load[j] == 0)
        m.update()

    # allowed supply deficit
    if args.supply_deficit_sce:
        m.addConstr(quicksum(supply_deficit[j] for j in trange) <= args.allowed_supply_deficit_frac *
                    quicksum(hh_load[j] + biz_load[j] + gm_load[j] +
                             irri_load[j] - curtailed_loads[j] for j in trange))
    else:
        m.addConstr(quicksum(supply_deficit[j] for j in trange) == 0)

    # Set model solver parameters
    m.setParam("FeasibilityTol", args.feasibility_tol)
    m.setParam("OptimalityTol", args.optimality_tol)
    m.setParam("Method", args.solver_method)
    m.setParam("TimeLimit", args.model_time_limit)
    m.setParam("OutputFlag", 1)

    # Solve the model
    m.optimize()

    # ------------------------- Results Output ------------------------- #
    caps_results, ts_results = results_retrieval(m, T)
    if not os.path.exists(os.path.join(args.results_dir, project_name)):
        os.makedirs(os.path.join(args.results_dir, project_name))
    processed_results = process_results(args, caps_results, ts_results, project_name)
    ts_results.round(decimals=3).to_csv(os.path.join(args.results_dir, project_name, 'ts_results.csv'))
    processed_results.round(decimals=3).to_csv(os.path.join(args.results_dir, project_name, 'processed_results.csv'))

    return None
