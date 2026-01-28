import requests
import json
import urllib3
import base64
import sys

inputdata = sys.argv[1]

# Set SDA parameter
identity = "demo@voltage.com"
sharedSecret = "voltage123"
SDA_Host = "pocdemo.voltagedemo.com"


# Set data to be protected
body = {
    "fields": [
        {
            "fieldName": "username",
            "format": "PREDEFINED::UNICODE_BASE32K",
            "data": [
                inputdata ]
        }
    ]
}

print("The Original Data")
print("===========================================================")
print(json.dumps(body.get('fields'), indent=4))
print("===========================================================")
# Disable warning for unverfied HTTPS certificate
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
# Standard Base64 Encoding
encodedBytes = base64.b64encode(sharedSecret.encode("utf-8"))
encodedSecret = str(encodedBytes, "utf-8")
# print(encodedStr)

url = "https://voltage-pp-0000." + SDA_Host + "/vibesimple/rest/v1/protect-fields"
vsauth_data = 'vsauth_data=' + '"' + encodedSecret + '",'
vsauth_identity_ascii = 'vsauth_identity_ascii=' + '"' + identity + '",'

headers = {
    'authorization': 'VSAuth vsauth_method="sharedSecret",' + vsauth_data + vsauth_identity_ascii + 'vsauth_version="200"',
    'content-type': 'application/json',
}

r = requests.post(url, data=json.dumps(body), headers=headers, verify=False)

if r.ok:
    fields = json.dumps(r.json().get('fields'), indent=4)
    print("The Protected Data")
    print("===========================================================")
    print(fields)
    print("===========================================================")
else:
    print("HTTP %i - %s, Message %s" % (r.status_code, r.reason, r.text))
