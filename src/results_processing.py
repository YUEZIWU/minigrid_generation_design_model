import numpy as np
import pandas as pd
from utils import get_cap_cost
from data_loader import get_solar_po


# capacities and time series results retrieval, making basic results from the model separated
def results_retrieval(m, T_hours):
    node_df = pd.DataFrame()
    node_df['solar_cap_kw'] = [m.getVarByName('solar_cap').X]
    node_df['diesel_cap_kw'] = [m.getVarByName('diesel_cap').X]
    node_df['batt_cap_kwh'] = [m.getVarByName('batt_cap').X]
    node_df['inverter_cap_kw'] = [m.getVarByName('inverter_cap').X]

    # get the ts data
    variable_names = [
        'solar_util[{}]', 'diesel_gen[{}]',
        'batt_level[{}]', 'batt_charge[{}]', 'batt_discharge[{}]',
        'hh_load[{}]', 'biz_load[{}]', 'gm_load[{}]', 'irri_load[{}]',
        'supply_deficit[{}]', 'curtailed_loads[{}]'
    ]
    ts_col_names = [
        'solar_util_kw', 'diesel_util_kw',
        'batt_level_kwh', 'batt_charge_kw', 'batt_discharge_kw',
        'hh_load_kw', 'biz_load_kw', 'gm_load_kw', 'irri_load_kw',
        'supply_deficit_kw', 'curtailed_load_kw'
    ]

    system_ts_df = pd.DataFrame(index=range(T_hours), columns=ts_col_names)
    for j in range(T_hours):
        for var_name, col_name in zip(variable_names, ts_col_names):
            system_ts_df.at[j, col_name] = m.getVarByName(var_name.format(j)).X

    return node_df, system_ts_df


def process_results(args, caps_results, ts_results, project_name):
    # Retrieve necessary model parameters and inputs data
    T = args.num_hour_simulation
    solar_po_hourly = get_solar_po(args, project_name)

    # Calculate demand, generation, solar uncurtailed / actual CF
    avg_total_demand = np.mean(ts_results.hh_load_kw + ts_results.biz_load_kw +
                               ts_results.gm_load_kw + ts_results.irri_load_kw - 
                               ts_results.supply_deficit_kw - ts_results.curtailed_load_kw)
    avg_hh_demand = np.mean(ts_results.hh_load_kw)
    avg_biz_demand = np.mean(ts_results.biz_load_kw)
    avg_gm_demand = np.mean(ts_results.gm_load_kw)
    avg_irri_demand = np.mean(ts_results.irri_load_kw)
    avg_supply_deficit = np.mean(ts_results.supply_deficit_kw)
    avg_curtailed = np.mean(ts_results.curtailed_load_kw)
    
    peak_total_demand = np.max(ts_results.hh_load_kw + ts_results.biz_load_kw +
                               ts_results.gm_load_kw + ts_results.irri_load_kw - 
                               ts_results.supply_deficit_kw - ts_results.curtailed_load_kw)
    peak_hh_demand = np.max(ts_results.hh_load_kw)
    peak_biz_demand = np.max(ts_results.biz_load_kw)
    peak_gm_demand = np.max(ts_results.gm_load_kw)
    peak_irri_demand = np.max(ts_results.irri_load_kw)
    peak_supply_deficit = np.max(ts_results.supply_deficit_kw)
    peak_curtailed = np.max(ts_results.curtailed_load_kw)

    avg_solar_gen = np.mean(ts_results.solar_util_kw)
    avg_diesel_gen = np.mean(ts_results.diesel_util_kw)
    avg_total_gen = avg_solar_gen + avg_diesel_gen
    solar_uncurtailed_cf = np.mean(solar_po_hourly) * args.solar_dc_eff
    solar_actual_cf = avg_solar_gen / np.sum(caps_results.solar_cap_kw) if np.sum(caps_results.solar_cap_kw) > 0 else 0

    avg_curtailed_kw = np.mean(ts_results.curtailed_load_kw)
    avg_supply_deficit_kw = np.mean(ts_results.supply_deficit_kw)

    # total capital cost and operation cost
    solar_cap_cost, battery_cap_cost_kwh, inverter_cap_cost_kw, diesel_cap_cost_kw = get_cap_cost(args)
    total_solar_cost = np.sum(caps_results.solar_cap_kw) * solar_cap_cost
    total_diesel_cost = np.sum(caps_results.diesel_cap_kw) * diesel_cap_cost_kw
    total_battery_cost = np.sum(caps_results.batt_cap_kwh) * battery_cap_cost_kwh
    total_inverter_cost = np.sum(caps_results.inverter_cap_kw) * inverter_cap_cost_kw
    diesel_d_p_kwh = args.diesel_cost_liter * args.liter_per_kwh / args.diesel_eff
    total_diesel_fuel_cost = np.sum(ts_results.diesel_util_kw) * diesel_d_p_kwh

    total_gen_cost = total_solar_cost + total_battery_cost + total_inverter_cost + total_diesel_cost + total_diesel_fuel_cost

    # Create arrays to store energy output & costs
    data_for_export = pd.DataFrame()

    data_for_export['solar_cap_kw'] = [np.sum(caps_results.solar_cap_kw)]
    data_for_export['diesel_cap_kw'] = [np.sum(caps_results.diesel_cap_kw)]
    data_for_export['battery_cap_kwh'] = [np.sum(caps_results.batt_cap_kwh)]
    data_for_export['inverter_cap_kw'] = [np.sum(caps_results.inverter_cap_kw)]

    data_for_export['peak_load_kw'] = [peak_total_demand]
    data_for_export['avg_load_kw'] = [avg_total_demand]
    data_for_export['avg_gen_kw'] = [avg_total_gen]
    data_for_export['avg_solar_gen_kw'] = [avg_solar_gen]
    data_for_export['avg_diesel_gen_kw'] = [avg_diesel_gen]
    data_for_export['solar_unc_cf'] = [solar_uncurtailed_cf]
    data_for_export['solar_act_cf'] = [solar_actual_cf]

    data_for_export['avg_curtailed_kw'] = avg_curtailed_kw
    data_for_export['avg_supply_deficit_kw'] = avg_supply_deficit_kw

    data_for_export['solar_cost'] = [total_solar_cost]
    data_for_export['diesel_cost'] = [(total_diesel_cost + total_diesel_fuel_cost)]
    data_for_export['diesel_cap_cost'] = [total_diesel_cost]
    data_for_export['diesel_fuel_cost'] = [total_diesel_fuel_cost]
    data_for_export['battery_cost'] = [total_battery_cost]
    data_for_export['inverter_cost'] = [total_inverter_cost]
    data_for_export['generation_cost'] = [total_gen_cost]
    data_for_export['LCOE'] = [total_gen_cost / (T * avg_total_demand)]

    data_for_export['avg_hh_load_kw'] = [avg_hh_demand]
    data_for_export['avg_biz_load_kw'] = [avg_biz_demand]
    data_for_export['avg_gm_load_kw'] = [avg_gm_demand]
    data_for_export['avg_irri_load_kw'] = [avg_irri_demand]
    data_for_export['avg_supply_deficit_kw'] = [avg_supply_deficit]
    data_for_export['avg_curtailed_kw'] = [avg_curtailed]
    
    data_for_export['peak_hh_load_kw'] = [peak_hh_demand]
    data_for_export['peak_biz_load_kw'] = [peak_biz_demand]
    data_for_export['peak_gm_load_kw'] = [peak_gm_demand]
    data_for_export['peak_irri_load_kw'] = [peak_irri_demand]
    data_for_export['peak_supply_deficit_kw'] = [peak_supply_deficit]
    data_for_export['peak_curtailed_kw'] = [peak_curtailed]

    return data_for_export