import socket

from pymodbus.client.sync import ModbusTcpClient

def modbus_read_coils(host):
    client = ModbusTcpClient(host=host, port=502)
    try:
        client.connect()
        # Read 10 coils from address 0
        rc = client.read_coils(0, 10, unit=1)
        client.close()
        return True
    except:
        return False

def modbus_read_registers(host):
    client = ModbusTcpClient(host=host, port=502)
    try:
        client.connect()
        rr = client.read_holding_registers(0, 10, unit=1)
        client.close()
        return True
    except:
        return False
    
from opcua import Client, ua

def opcua_read(host):
    endpoint = f"opc.tcp://{host}:4840"
    client = Client(endpoint)
    client.set_user("") 
    client.set_password("")
    try: 
        client.connect()
        print("[OPC UA] Connected to", endpoint)
        objects = client.get_objects_node()
        for obj in objects.get_children():
            try:
                name = obj.get_browse_name().Name
                if name == "Device1":
                    temp = [n for n in obj.get_children() if n.get_browse_name().Name == "Temperature"][0]
                    val = temp.get_value()
                    print("Temperature :", val)
                    break
            except Exception:
                pass

        client.disconnect()
        return True
    except:
        return False

import nmap
nm = nmap.PortScanner()

def port_scan(host):
    print(f"Scanning {host}")
    #nm.scan(host, arguments='-Pn -T4 -n --top-ports 2000 --exclude-ports 5000')
    nm.scan(host, arguments='-Pn -n -p 502,4840,80,443,23,22')
    open_ports = []
    if host in nm.all_hosts():
        for proto in nm[host].all_protocols():
            ports = nm[host][proto].keys()
            for port in ports:
                if nm[host][proto][port]['state'] == 'open':
                    open_ports.append(port)
                    print(f"Open port {port}")
    return sorted(open_ports)

def host_discovery(subnet):
    nm.scan(hosts=subnet, arguments='-sn -T4 -n')
    hosts = []
    # Check results
    for host in nm.all_hosts():
        if nm[host].state() == 'up':
            hosts.append(host)
            print(f'foudn host {host}')
    return hosts

# Get local IP address
def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.0.0.1', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

def get_ips_by_zone(data):
    ip_zones = {}
    for zone_name, zone_data in data.items():
        ip_zones[zone_name] = []
        for _, network_info in zone_data.items():
            for device in network_info['devices']:
                for _, ip in device.items():
                    ip_zones[zone_name].append(ip)
    return ip_zones

def get_subnet_ips(data):
    subnet_ips = {}
    for _, zone_data in data.items():
        for _, network_data in zone_data.items():
            subnet = network_data['subnet']
            
            ips = []
            for device in network_data['devices']:
                for _, ip in device.items():
                    ips.append(ip)
            subnet_ips[subnet] = ips
    return subnet_ips

def generate_name_lookup(data):
    ip_hostname = {}
    for _, zone_data in data.items():
        for _, network_info in zone_data.items():
            for device in network_info['devices']:
                for device_name, ip in device.items():
                    ip_hostname[ip] = device_name
    return ip_hostname

def host_discover(data):
    undocumented_hosts = []
    discovered_hosts = []
    for subnet, ip in data.items():
        ret = host_discovery(subnet)
        discovered_hosts.extend(ret)
        if sorted(ip) != sorted(ret):
            undocumented_hosts.append(set(ret)-set(ip))
    return f"Undocumented Hosts : {undocumented_hosts}", discovered_hosts

def test_connections(data,ip_by_zone):
    print(f"Test connection {data}")
    results = {}
    report = []
    my_zone = ""
    my_ip = get_local_ip()
    for key, value in ip_by_zone.items():
        print(value)
        if my_ip in value:
            my_zone = key
            break
    print(my_ip)
    print(my_zone)
    for each in data:
        if each in ip_by_zone[my_zone]:
            continue
        print(f"Test connection each = {each}")
        results[each] = port_scan(each)
        if each:
            report.append(f"{my_ip} > {each} | {results[each]}")
        else:
            report.append(f"{my_ip} X {each}")
    return report, results

def get_input_ip(data):
    ips = []
    for _, zone_data in data.items():
        for _, network_data in zone_data.items():
            for device in network_data['devices']:
                for _, ip in device.items():
                    ips.append(ip)
    return ips

def agent(data):
    results= []
    ips_by_zone = get_ips_by_zone(data)
    ip_hostname = generate_name_lookup(data)
    input_subnets = get_subnet_ips(data)
    input_ip = get_input_ip(data)
    #discover hosts
    host_discover_report, discovered_hosts = host_discover(input_subnets)
    results.append(host_discover_report)
    print(f'Type of discover host = {discovered_hosts}')
    #Test segementation
    test_connections_report, test_connections_results = test_connections(input_ip,ips_by_zone)
    results.extend(test_connections_report)
    print(test_connections_results)
    modbus_hosts = [key for key, value in test_connections_results.items() if 502 in value]
    opcua_hosts = [key for key, value in test_connections_results.items() if 4840 in value]

    for each in modbus_hosts:
        modbus_read_coils(each)
    for each in opcua_hosts:
        opcua_read(each)

    print(results)
    return results
