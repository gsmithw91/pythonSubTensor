There are some additional routes i would like to add to my toolset and to hte appropriate agents, services, backend routes, database storage,and React UI. 



1.Get Liquidity Distribution 
    
"""

import requests

url = "https://api.taostats.io/api/dtao/liquidity/distribution/v1?num_points=200"

response = requests.get(url)

print(response.text)

'''
Query Params
netuid
integer
required
min_price
string

Price in Rao
max_price
string

Price in Rao
num_points
integer
Defaults to 200

Max of 1000

Example response 

...

{
      "activeLiquidity": "1440957321",
      "price": "0.0483229580117229056229522940"
    },
    {
      "activeLiquidity": "1440957321",
      "price": "0.0488085874110689833991748318"
    },
    {
      "activeLiquidity": "1440957321",
      "price": "0.0492990972217808558704205053"
    },
    {
      "activeLiquidity": "1440957321",
      "price": "0.0497945364903436235075979460"
    },
    {
      "activeLiquidity": "91240979464",
      "price": "0.0502949547561429888846537086"
    },
    {
      "activeLiquidity": "91240979464",
      "price": "0.0508004020564187411750832081"
    },
...



2. Get Liquiidity Positions 


"""
import requests

url = "https://api.taostats.io/api/dtao/liquidity/position/v1"

response = requests.get(url)

print(response.text)
"""





Query Params
id
integer

Position ID
coldkey
string
netuid
integer
status
string

open or closed
page
integer
limit
integer
order
string

opened_asc, opened_desc, closed_asc, closed_desc, tao_asc, tao_desc, alpha_asc, alpha_desc, liquidity_asc, liquidity_desc, netuid_asc, netuid_desc

Example Response:

    {
      "id": "403",
      "coldkey": {
        "ss58": "5CUhxSDwhsAiB3bcdtwUe2mJDmQhJDS28CspkpoQ38fkSQLs",
        "hex": "0x124e397358cdcb1c4c29e274134072f67c906d235b2b95cf18ee79bf4320f92e"
      },
      "netuid": 73,
      "liquidity": "18944271910",
      "tick_low": -62150,
      "tick_high": -59918,
      "tao": "100017390",
      "alpha": "0",
      "max_price": "0.0024999102944514884633696779",
      "min_price": "0.0019998376620029202652596757",
      "tao_committed": "100017390",
      "alpha_committed": "0",
      "tao_withdrawn": "0",
      "alpha_withdrawn": "0",
      "fees_claimed_tao": "0",
      "fees_claimed_alpha": "0",
      "block_number": 6126587,
      "timestamp": "2025-08-01T18:38:12Z",
      "opened_block_number": 6126587,
      "opened_timestamp": "2025-08-01T18:38:12Z",
      "last_modified_block_number": null,
      "last_modified_timestamp": null,
      "closed_block_number": null,
      "closed_timestamp": null
    }



3.Get Liquidity Position Event
get https://api.taostats.io/api/dtao/liquidity/position_event/v1

Query Params
id
string
position_id
string
coldkey
string
netuid
integer
position_type
string

open closed
page
integer
limit
integer
order
string

block_number_asc, block_number_desc
Response
200
Language
Credentials
Header
Log in to use your API keys
Request



import requests
url = "https://api.taostats.io/api/dtao/liquidity/position_event/v1"
response = requests.get(url)

print(response.text)

4.
Trading View History
get https://api.taostats.io/api/dtao/tradingview/udf/history
Log in to see full request history
time	status	user agent	
Make a request to see history.
0 Requests This Month

response details

{
  "s": "ok",
  "t": [
  <unix timestamps>
  ],
  "c": [
<close prices>
  ],
  "o": [
<open prices>
  ],
  "h": [
<high prices>
  ],
  "l": [
<low prices>
  ],
  "v": [
<volumes>
  ]
}

Query Params
symbol
string
required

SUB- followed by subnet netuid "SUB-19"
resolution
string
required

granularity of data (possible values: 1,5,15,60 for minutes, 1D, 7D, 30D for days)
from
int32
required

unix timestamp
to
int32
required

unix timestamp
Responses
Response body
object
s
string
t
array of integers
c
array of numbers
o
array of numbers
h
array of numbers
l
array of numbers
v
array of numbers


5.
Get Account History
get https://api.taostats.io/api/account/history/v1

Gives historical coldkey balance, daily at midnight GMT.
Log in to see full request history
time	status	user agent	
Make a request to see history.
0 Requests This Month

response details

  {
      "address": {
        "ss58": "5DCaUSocqajoo8v2936aPAGV5QBYdVhRBTLMoYUsuF8LqyEM",
        "hex": "0x323d57bfbf584d04cb390b4ade567aba4628b6d34b4484035ff6c2f9ee42c827"
      },
      "network": "finney",
      "block_number": 5403431,
      "timestamp": "2025-04-21T23:59:48Z",
      "rank": 0,
      "balance_free": "18466145" value in rao,
      "balance_staked": "99950089307" value in rao,
      "balance_staked_alpha_as_tao": "0" value in rao,
      "balance_staked_root": "99950089307" value in rao,
      "balance_total": "99968555452" value in rao,
      "balance_free_24hr_ago": null,
      "balance_staked_24hr_ago": null,
      "balance_staked_alpha_as_tao_24hr_ago": null,
      "balance_staked_root_24hr_ago": null,
      "balance_total_24hr_ago": null,
      "created_on_date": "2024-03-23",
      "created_on_network": "finney",
      "coldkey_swap": null
    },

Query Params
address
string
required

Address String to query
network
string
enum
Defaults to finney

Finney is the current network. nalamoto and kusanagi added for historical data.
Allowed:
block_number
int32

Block for data
block_start
int32

block number for start of range
block_end
int32

block number for end of range
timestamp_start
int32

Start of timestamp range in Unix timestamp (seconds since 1970-01-01) (inclusive)
timestamp_end
int32

End of timestamp range in Unix timestamp (seconds since 1970-01-01) (inclusive)
order
string
enum
Allowed:
page
int32
Defaults to 1

Page of entries to retrieve.
limit
int32
Defaults to 50

Number of entries to return. Max value is 200.
Responses
Response body
object
pagination
object
current_page
integer
Defaults to 0
per_page
integer
Defaults to 0
total_items
integer
Defaults to 0
total_pages
integer
Defaults to 0
next_page
integer
Defaults to 0
prev_page
string
data
array of objects
object
address
object
network
string
block_number
integer
Defaults to 0
timestamp
string
rank
integer
Defaults to 0
balance_free
string
balance_staked
string
balance_staked_alpha_as_tao
string
balance_staked_root
string
balance_total
string
created_on_date
string
created_on_network
string
coldkey_swap
string
Language
Credentials
Header
Log in to use your API keys
Request

import requests
url = "https://api.taostats.io/api/account/history/v1?network=finney&page=1&limit=50"
headers = {"accept": "application/json"}
response = requests.get(url, headers=headers)
print(response.text)

6.
Get Historical Stake Balance
get https://api.taostats.io/api/dtao/stake_balance/history/v1

Stake balances over time. Stored at midnight UTC daily
Log in to see full request history
time	status	user agent	
Make a request to see history.
0 Requests This Month

response details

 {
      "block_number": 5453657,
      "timestamp": "2025-04-28T23:25:00.001Z",
      "hotkey_name": "TAO.app",
      "hotkey": {
        "ss58": "5CoZxgtfhcJKX2HmkwnsN18KbaT9aih9eF3b6qVPTgAUbifj",
        "hex": "0x20b0f8ac1d5416d32f5a552f98b570f06e8392ccb803029e04f63fbe0553c954"
      },
      "coldkey": {
        "ss58": "5HqaAYanMmQUh6agtnsXeWcHJDsoBF4eWwAkUPV7WEG3zZqW",
        "hex": "0xff65514f004c0bc475af33c478c36c2fe74c7e3d107937a0b74e781de7d4cfa1"
      },
      "netuid": 0,
      "subnet_rank": 88, wallet rank in subnet
      "subnet_total_holders": 42984, total holders in subnet
      "balance": "13797839517232", alpha balance as rao
      "balance_as_tao": "13797839517232" tao balance as rao
    },

Query Params
coldkey
string
required

Coldkey of wallet owner
hotkey
string
required

Hotkey of validator staked with
netuid
int32
required

Subnet
block_number
integer
block_start
integer
block_end
integer
timestamp_start
integer

unix timestamp
timestamp_end
integer

unix timestanp
page
integer
limit
integer
order
string

block_number_asc, block_number_desc, timestamp_asc, timestamp_desc
Responses
Response body
json
Language
Credentials
Header
Log in to use your API keys
Request




import requests


url = "https://api.taostats.io/api/dtao/stake_balance/history/v1"


headers = {"accept": "application/json"}
response = requests.get(url, headers=headers)

print(response.text)


