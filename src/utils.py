import argparse, yaml

def get_args():
    # Retrieves command line arguments and loads additional parameters from a YAML file.
    # Returns: argparse.Namespace: The namespace object containing all parameters.
    parser = argparse.ArgumentParser(description='Load parameters')
    parser.add_argument('--params_filename',
                        type=str,
                        default='src/params.yaml',
                        help='Path to the YAML file containing model parameters')
    args = parser.parse_args()
    with open(args.params_filename, 'r') as file:
        config = yaml.load(file, Loader=yaml.FullLoader)
    for key, value in config.items():
        setattr(args, key, value)
    return args


def annualization_rate(i, years):
    return (i * (1 + i) ** years) / ((1 + i) ** years - 1)


def get_cap_cost(args):
    years = args.num_hour_simulation / 8760

    # Annualize capacity costs for model
    annualization_solar = annualization_rate(args.i_rate, args.annualize_years_solar)
    annualization_battery_la = annualization_rate(args.i_rate, args.annualize_years_battery_la)
    annualization_battery_inverter = annualization_rate(args.i_rate, args.annualize_years_battery_inverter)
    annualization_diesel = annualization_rate(args.i_rate, args.annualize_years_diesel)

    solar_cap_cost = years * annualization_solar * float(args.solar_cost_kw)
    battery_la_cap_cost_kwh = years * annualization_battery_la * float(args.battery_la_cost_kwh)
    battery_inverter_cap_cost_kw = years * annualization_battery_inverter * float(args.battery_inverter_cost_kw)
    diesel_cap_cost_kw = years * annualization_diesel * float(args.diesel_cap_cost_kw) * args.reserve_req
    return solar_cap_cost, battery_la_cap_cost_kwh, battery_inverter_cap_cost_kw, diesel_cap_cost_kw