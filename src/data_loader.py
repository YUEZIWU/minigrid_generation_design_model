import numpy as np
import pandas as pd
import os


# For fixed, household (hh), business (biz), and grinding mill (gm) loads
def get_fixed_load_data(args, project_name, file_type):
    """ Load load data from CSV; parameters define file location and type. """
    file_path = f"{args.data_dir}/{project_name}/{file_type}_load.csv"
    try:
        csv_file = pd.read_csv(file_path, index_col=0)
        return csv_file.iloc[:, 0].values
    except FileNotFoundError:
        print(f"File {file_path} not found.")
    except Exception as e:
        print(f"Error: {e}")


# loading capacities of solar, battery, inverter, diesel, and motor
def get_caps(args, project_name):
    csv_file = pd.read_csv(f'{args.data_dir}/{project_name}/caps.csv', index_col=0)
    caps = [csv_file['solar_cap_kw'].values[0],
            csv_file['batt_cap_kwh'].values[0],
            csv_file['inv_cap_kw'].values[0],
            csv_file['diesel_cap_kw'].values[0],
            csv_file['motor_kw'].values[0]]
    return caps


def get_solar_po(args, project_name):
    solar_po_df = pd.read_csv(f'{args.data_dir}/{project_name}/solar_po.csv')
    solar_po = np.array(solar_po_df)[:, 1]
    return solar_po


# target curtailment application
def get_curtailable_load(args, project_name):
    if args.allow_curtailable_load:
        curtailable_load = np.array(pd.read_csv(f'{args.data_dir}/{project_name}/curtailable_loads.csv', index_col=0))[:, 0]
    else:
        curtailable_load = np.zeros(args.num_hour_simulation)
    return curtailable_load


# get the grinding mill costs
def get_flex_gm_ts(args, project_name):
    source_dir = f'{args.data_dir}/{project_name}/flex_gm'
    gm_list = [name.rstrip('.csv') for name in os.listdir(f'{source_dir}') if name.startswith('gm_daily')]
    gm_daily_list = []
    for gm_id in gm_list:
        gm_daily_ts = np.array(pd.read_csv(f'{source_dir}/{gm_id}.csv'))
        gm_daily_list.append(gm_daily_ts)
    if gm_daily_list:
        gm_daily_array = np.stack(gm_daily_list, axis=0)
    else:
        gm_daily_array = np.zeros((1, len(args.num_hour_simulation), 2))
    return gm_daily_array


# read the irrigation land area
def read_irrigation_area(args, project_name):
    source_dir = f'{args.data_dir}/{project_name}'
    irrigation_area_m2 = pd.read_csv(os.path.join(source_dir, 'irri_area.csv'))["AreaSqM"].sum()
    return irrigation_area_m2


# rainfall daily data
def get_rainfall_daily(args, project_name):
    rain_rate_daily_mm = np.array(pd.read_csv(f'{args.data_dir}/{project_name}/rain_rate_mm.csv', index_col=0))[:, 0]
    return rain_rate_daily_mm
