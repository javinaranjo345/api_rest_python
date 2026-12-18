import requests

url = "https://open-weather13.p.rapidapi.com/city"

querystring = {"city":"madrid","lang":"ES"}

headers = {
	"x-rapidapi-key": "21af8ae092mshf746e72678417d6p1a838djsne7d85862c1f7",
	"x-rapidapi-host": "open-weather13.p.rapidapi.com"
}

response = requests.get(url, headers=headers, params=querystring)

print(response.json())