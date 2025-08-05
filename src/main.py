from model import create_energy_model
from utils import get_args

if __name__ == '__main__':

    args = get_args()
    case_name_lists = [f'case_{str(i).zfill(3)}' for i in range(1, 201)]
    for case_name in case_name_lists:
        print(f'Case Name: {case_name}')
        create_energy_model(args, case_name, irrigation_area_m2=0)


    # mg_lists = ['agoro', 'apwoyo', 'aweno-olwi', 'ayuu-alali', 'kapeta', 'labayango', 'lapidiyenyi', 
    #             'lelapwot', 'logwak', 'loromibeng', 'muddu-central', 'ngomoromo', 'otaa', 'paloga', 
    #             'peny-buk', 'potika']
    
    # for mg_name in mg_lists:
    #     project_list = [f'{mg_name}/hh', f'{mg_name}/biz', f'{mg_name}/gm', f'{mg_name}/hh_biz', 
    #                     f'{mg_name}/hh_gm', f'{mg_name}/biz_gm', f'{mg_name}/hh_biz_gm']

    #     for project_name in project_list:
    #         print(f'Project: {project_name}')
    #         create_energy_model(args, project_name, irrigation_area_m2=0)


# if __name__ == '__main__':

#     args = get_args()
#     mg_lists = ['agoro', 'apwoyo', 'aweno-olwi', 'ayuu-alali', 'kapeta', 'labayango', 'lapidiyenyi', 
#                 'lelapwot', 'logwak', 'loromibeng', 'muddu-central', 'ngomoromo', 'otaa', 'paloga', 
#                 'peny-buk', 'potika']
    
#     # Create a results dictionary to store maximum irrigation areas
#     max_irrigation_results = {}
    
#     for mg_name in mg_lists:
#         project_name = f'{mg_name}/hh_biz_gm_irri'
#         irrigation_area_m2 = 0.0
#         max_area_found = False
        
#         print(f"\nTesting: {mg_name}")
        
#         while not max_area_found:
#             print(f'Project: {project_name}, Testing Irrigation Area: {irrigation_area_m2} m²')
#             try:
#                 create_energy_model(args, project_name, irrigation_area_m2)
            
#                 # If successful, record this area as feasible and increase for next iteration
#                 print(f'✓ Feasible at {irrigation_area_m2} m²')
#                 max_irrigation_results[mg_name] = irrigation_area_m2
                
#                 # Increase irrigation area for next iteration
#                 irrigation_area_m2 += 5000.0
            
#             except Exception as e:
#                 # If we get an exception, we've found the maximum (previous value)
#                 max_area = max_irrigation_results.get(mg_name, 0)
#                 print(f'✗ Error at {irrigation_area_m2} m²: {e}')
#                 print(f'Maximum irrigation area for {mg_name}: {max_area} m²')
#                 max_area_found = True  # This will exit the while loop

#     # Print summary of results
#     print("\n===== SUMMARY OF MAXIMUM IRRIGATION AREAS =====")
#     for mg_name, max_area in max_irrigation_results.items():
#         print(f"{mg_name}: {max_area} m²")
    
#     # Optionally save results to a CSV file
#     try:
#         import csv
#         with open('max_irrigation_results.csv', 'w', newline='') as csvfile:
#             writer = csv.writer(csvfile)
#             writer.writerow(['AreaSqM'])
#             for mg_name, max_area in max_irrigation_results.items():
#                 writer.writerow([max_area])
#     except Exception as e:
#         print(f"Could not save results to CSV: {e}")