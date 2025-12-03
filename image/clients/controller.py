import time
import yaml
import sys
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
import os

if len(sys.argv) > 2:
    print("Too many arguemnts")
    exit()
filename = sys.argv[1] if len(sys.argv) > 1 else 'input.yaml'

start_time = time.time()

with open(filename) as f:
    input = yaml.safe_load(f)
zones = input['zones']
flows = input['flows']

devices = []
ip_hostname = {}
for zone_name, zone_data in zones.items():
    for network_name, network_info in zone_data.items():
        for device in network_info['devices']:
            for device_name, ip in device.items():
                devices.append(ip)
                ip_hostname[ip] = device_name

print(f'Agents: {devices}')

#Encode intput file to send
yaml_zones = yaml.dump(zones).encode('utf-8')
yaml_flows = yaml.dump(flows).encode('utf-8')

#Post funtion for thread handler
def post_to_device(device):
    #print(f"send to {device}")
    try:
        response = requests.post(
            f"http://{device}:5000/call_agent",
            data=yaml_zones,
            headers={'Content-Type': 'application/x-yaml'}
        )
        response.raise_for_status()
        return device, response.json(), None
    except requests.Timeout:
        return device, None, "Timeout"
    except requests.RequestException as e:
        return device, None, str(e)
    
max_workers = min(25, len(devices))

with ThreadPoolExecutor(max_workers=max_workers) as executor:
    futures = [executor.submit(post_to_device, device) for device in devices]
    
    for future in as_completed(futures):
        device, zone_results, error = future.result()
        if error:
            print(f"Failed to connect to host {ip_hostname[device]} ({device})")
            with open(f'reports/{ip_hostname[device]}.txt', 'w') as f:
                f.write(error)
        else:
            print(f"Successfully recieved report from host {ip_hostname[device]} ({device})\n")
            with open(f'reports/{ip_hostname[device]}.txt', 'w') as f:
                for each in zone_results:
                    f.write(f"{each}\n")


print("Reports are located in reports folder.\n")

final_results = []
with os.scandir("/app/reports") as entries:
    for entry in entries:
        if entry.is_file():
            with open(entry.path) as f:
                lines = f.readlines()
                for row in lines:
                    temp = row.split("[")
                    if len(temp)>1:
                        if len(temp[1].strip('\n'))>1:
                            final_results.append(row)
                        

with open("/app/reports/final_results.txt", 'w') as f:
    for line in final_results:
        if line.replace("[", "").replace("]", "").strip('\n') in flows:
            f.write(f'✓ {line}')
        else: f.write(f'✗ {line}')


elasped_time = int(time.time()-start_time)

hours = elasped_time // 3600
minutes = (elasped_time % 3600) // 60
seconds = elasped_time % 60

#Print Elasped Time
#print(f"Execution time: {hours}h {minutes}m {seconds}s")