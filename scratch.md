I would like for you to first get a comprehensive view of the outline of my project, essentially a quant trading system using Python and and a React frontend

I have 
    -Agents with multiple capabilities 
        -Orchestrator agent should be main interaction and delegate to other agents as needed. Currently using state graph would want make sure agents individually are able to peform taskss and return information  back to orchestrator 
    -Services 
        -Multiple backend services that should be running
            -Alerts, notifications,datab retrieval cleaning and storage 
        -Discord Service to get updates and allow interaction gated by IDS
    -React frontend
        -Allows easy to use interaction with backend srevices and Agents
    -Sercer 
        -Backend routes thaat can be used in the front end to achieve different goals 


I would like to make sure I have a good set up with consistent logging so that I can run tests and scripts and get good feedback. 
The current tests folder has many different tests as so the scripts folder. 


I believe i have the pieces to set up and automated tradding system. The idea is that an agent can pull portfolio and subnet data (backfilling data if necessary) and make decisions about, how/when to make trades.

    I think I could benefit from the introduction of a  paper trading system as well. 

    The paper trading systems should use real TAO subnet alpha prices to allow uses to 'paper trade' money into the system.
        -Using a real US dollar amount to purchase TAO
        -Using real TAO and subnet alpha prices to purchase subnet alpha 
        -Have a  fake wallet that users can store amounts and use for paper trading.
    
    We should give agents the ability to paper trade based on different strategies and other parameters and allow the agents to compete for the best strategy. 
    
    The system should also be able to handle hypothetical past trades as in 
        If I bought 10 TAO two weeks ago and staked it in these subnets and applied X strategy for 2 weeks? Where could my profit have gone.
    
    It would also be interesting to have a way to come up with stratgies that would have maximized your gains based on the OHLC historic data that  can be found in the databases 
    
    The paper trading system should be able to be used VIA discord for all users in the currently used alerts channel. 
    

Please also review anywhere in the code that is using environment variables so that i can make sure .env contains the appropriate information. 

I would like to centralize the configruation as much as possible. Additionally reoganizing the project/folder structure to make sure it is modular and scalable.

    It would be nice to have flexbility to add systems agents and routes as needed and scale the project. 
    Not sure how i would achieve this or if it is possible via python by it would be nice to have a hot reload feature similar    






