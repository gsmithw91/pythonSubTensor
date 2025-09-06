startinScript.md



I think we need to take a look at creating the orehcstrator that will use the following agents 


subnet_data_agent.py- grabs subnet data and exports it to a csv file
data_loader_agent.py- loads data from a csv file  combines and performs necessary transformations and exports it to a csv file
stake_agent.py- used to check wallet balance, wallet staking, and to add and remove stake from subnet 
strategy_agent.py- used to generate investment strategies based on data from the data_loader_agent and subnet_data_agent
analysis_agent.py- used to perform analysis on data from the data_loader_agent and subnet_data_agent
decision_agent.py- used to make decisions based on data from the data_loader_agent and subnet_data_agent

The orchestrator will be able to assist susers with these things 

For example a user could ask to stake TAO on a subnet and the orchestrator delegates this to the appropate agents 
The user should should also be able to ask  questions that would invoke use of other agetnts.
For example a user could request subnet 53 data and the orchestrator would delegate this to the subnet_data_agent and export it to a csv file 
and then performe some analysis  and decision using the agents and checking with teh strategy agent. 

The orchestrator should server as thecentral brain and should be able to give and recive responses. 

@app_enhanced.py contains the backend that will be used to communicate with thre orchestrator. If you have any other suggestions let me know. Epsecially regarding the entire architecture..
