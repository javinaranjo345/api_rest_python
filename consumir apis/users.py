import requests

url = "https://jsonplaceholder.typicode.com/users"
url =+ '?username=Kamren&id=5'
response = requests.get(url)

print(response.json())


import requests
url = "https://jsonplaceholder.typicode.com/users"
querystring = {"name":"Clementina DuBuque"}
response = requests.get(url, params=querystring)
print(response.json())
