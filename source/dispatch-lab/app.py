"""The complete web interface, authored in Python with Streamlit."""
from copy import deepcopy
from pathlib import Path
import json
import streamlit as st
from agents import AGENT_INFO, LearningAgent, HierarchicalAgent
from scenarios import preset, validate, PRESET_NAMES
from simulation import compare, train, memory_demo, csv_results, json_results
from visuals import hero_image, route_image, architecture_image

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title="Dispatch Lab",page_icon="📦",layout="wide",initial_sidebar_state="collapsed")

def load_preset(name):
    s=preset(name)
    st.session_state["preset_name"]=name
    for key in ("weather","deadline","pickup_time","urgent","peak_hour"):
        st.session_state[key]=s[key]
    st.session_state["route_count"]=len(s["routes"])
    for i in range(8):
        r=s["routes"][i] if i<len(s["routes"]) else dict(id=chr(65+i),name=f"Road {i+1}",distance=10.0,base_time=30.0,cost=120.0,traffic="light",rain_delay=4.0,exposure=.3,peak_delay=2.0,closed=False)
        for key,value in r.items():st.session_state[f"r{i}_{key}"]=value
    st.session_state.pop("memory_result",None)

if "learner" not in st.session_state:
    st.session_state["learner"]=LearningAgent()
if "preset_name" not in st.session_state:
    load_preset("normal")
learner=st.session_state["learner"]

st.image(hero_image(),width="stretch")
lab,architectures=st.tabs(["🚚  Delivery lab","🧩  Agent architectures"])
with lab:
    st.subheader("What is happening out there?")
    cards=st.columns(3)
    for col,(key,name),icon,description in zip(cards,PRESET_NAMES.items(),["☀️","🚦","🌧️"],["Normal traffic and good weather","Heavy traffic with multiple routes","Heavy traffic, rain, and an urgent order"]):
        with col:
            with st.container(border=True):
                st.subheader(f"{icon} {name}")
                st.caption(description)
                st.button("Selected" if key==st.session_state["preset_name"] else "Try this scenario",key="choose_"+key,type="primary" if key==st.session_state["preset_name"] else "secondary",on_click=load_preset,args=(key,),width="stretch")

    left,right=st.columns([1.2,1],gap="large")
    with left:
        with st.container(border=True):
            st.subheader("🗺️ Set the delivery conditions")
            c1,c2,c3=st.columns([1.3,1,1])
            c1.selectbox("Weather",["clear","rain"],key="weather",format_func=lambda v:"Clear skies" if v=="clear" else "Rain")
            c2.number_input("Deadline (min)",min_value=1.0,max_value=300.0,step=1.0,key="deadline")
            c3.number_input("Pickup (min)",min_value=0.0,max_value=60.0,step=1.0,key="pickup_time")
            c1,c2,c3=st.columns(3)
            c1.toggle("Urgent order",key="urgent")
            c2.toggle("Peak hour",key="peak_hour")
            c3.button("Reset preset",on_click=load_preset,args=(st.session_state["preset_name"],))
            with st.expander("Edit routes and road conditions"):
                st.number_input("Number of routes",min_value=1,max_value=8,step=1,key="route_count")
                for i in range(st.session_state["route_count"]):
                    with st.expander(f"Route {chr(65+i)}",expanded=i==0):
                        st.text_input("Road name",key=f"r{i}_name")
                        a,b,c=st.columns(3)
                        a.number_input("Distance (km)",min_value=.1,max_value=100.0,step=.1,key=f"r{i}_distance")
                        b.number_input("Base travel (min)",min_value=1.0,max_value=180.0,step=1.0,key=f"r{i}_base_time")
                        c.number_input("Cost (Rs)",min_value=0.0,max_value=10000.0,step=5.0,key=f"r{i}_cost")
                        a,b,c=st.columns(3)
                        a.selectbox("Traffic",["light","moderate","heavy"],key=f"r{i}_traffic")
                        b.number_input("Rain delay (min)",min_value=0.0,max_value=120.0,step=1.0,key=f"r{i}_rain_delay")
                        c.number_input("Peak delay (min)",min_value=0.0,max_value=120.0,step=1.0,key=f"r{i}_peak_delay")
                        a,b=st.columns(2)
                        a.number_input("Rain exposure (0–1)",min_value=0.0,max_value=1.0,step=.05,key=f"r{i}_exposure")
                        b.checkbox("Road closed",key=f"r{i}_closed")
            scenario={key:st.session_state[key] for key in ("weather","deadline","pickup_time","urgent","peak_hour")}
            scenario["routes"]=[{key:st.session_state[f"r{i}_{key}"] for key in ("id","name","distance","base_time","cost","traffic","rain_delay","exposure","peak_delay","closed")} for i in range(st.session_state["route_count"])]
            original=preset(st.session_state["preset_name"])
            scenario.update(id=original["id"],name=original["name"])
            if scenario!=original:scenario.update(id="custom",name="Custom delivery")
            try:validate(scenario)
            except ValueError as exc:st.error(str(exc));st.stop()
            fingerprint=json.dumps(scenario,sort_keys=True)
            if st.session_state.get("scenario_fingerprint")!=fingerprint:
                st.session_state["hierarchy"]=HierarchicalAgent(scenario)
                st.session_state["scenario_fingerprint"]=fingerprint
                st.session_state.pop("memory_result",None)
            results=compare(scenario,learner)
            agent_ids=[x[0] for x in AGENT_INFO]
            names={x[0]:x[1] for x in AGENT_INFO}
            descriptions={x[0]:x[2] for x in AGENT_INFO}
            selected=st.session_state.get("selected_agent","reflex")
            r=next(x for x in results if x["agent"]==selected)
            st.image(route_image(scenario,r["route"]),width="stretch")
            st.caption("Schematic routes • Estimates include pickup time")
    with right:
        with st.container(border=True):
            st.subheader("🤖 Inside the decision")
            selected=st.selectbox("Inspect an agent",agent_ids,format_func=lambda x:names[x]+" Agent",key="selected_agent")
            r=next(x for x in results if x["agent"]==selected)
            st.caption(descriptions[selected])
            a,b,c=st.columns(3)
            a.metric("Chosen route",r["route"] or "None")
            b.metric("Predicted",f"{r['predicted']:g} min" if r["predicted"] is not None else "—")
            c.metric("Simulated",f"{r['actual']:g} min" if r["actual"] is not None else "—")
            if r["status"]=="blocked":st.error("No open route. Delivery is blocked.")
            elif r["on_time"]:st.success("Delivered within the deadline")
            else:st.warning("Delivered after the deadline")
            st.markdown("**Decision trace**")
            for i,line in enumerate(r["trace"],1):st.write(f"{i}. {line}")
            if r["agent"]=="model":
                with st.expander("View the internal state"):st.json(r["detail"]["state"])
            if r["detail"].get("scores"):
                with st.expander("View route calculations"):st.dataframe(r["detail"]["scores"],hide_index=True,width="stretch")
            st.button("Run all agents",type="primary",width="stretch",help="All agents are recalculated using the current inputs on each interaction.")

    st.subheader("📊 Same delivery. Seven perspectives.")
    a,b,c,d=st.columns(4)
    a.metric("Agents compared",7)
    b.metric("On time",f"{sum(r['on_time'] for r in results)}/7")
    c.metric("Routes chosen",len({r["route"] for r in results if r["route"]}))
    d.metric("Deadline",f"{scenario['deadline']:g} min")
    rows=[{"Agent":names[r["agent"]],"Route":r["route"] or "—","Predicted (min)":r["predicted"],"Simulated (min)":r["actual"],"Cost (Rs)":r["cost"],"Outcome":"Blocked" if r["status"]=="blocked" else "On time" if r["on_time"] else "Late"} for r in results]
    st.dataframe(rows,hide_index=True,width="stretch",row_height=44)
    st.caption("Same inputs and outcome model for every agent. Predicted times can differ from simulated delivery times.")
    a,b=st.columns(2)
    a.download_button("Download CSV",csv_results(scenario,results),"delivery-results.csv","text/csv",width="stretch")
    b.download_button("Download JSON",json_results(scenario,results),"delivery-results.json","application/json",width="stretch")

    st.subheader("🌱 Learn. Remember. Take the next step.")
    a,b,c=st.columns(3)
    with a:
        with st.container(border=True):
            st.subheader("🔄 Better with each trip")
            st.write("Try each open road and learn from its delivery time.")
            count=sum(learner.prediction(route,scenario)["count"] for route in scenario["routes"])
            st.caption(f"{count} previous trips in the current route contexts")
            if st.button("Train 3 rounds",type="primary",width="stretch"):
                records=train(learner,scenario,3)
                st.session_state["training_notice"]=f"Recorded {len(records)} trips."
                st.rerun()
            if st.button("Reset learning",width="stretch"):
                st.session_state["learner"]=LearningAgent();st.session_state.pop("training_notice",None);st.rerun()
            if st.session_state.get("training_notice"):st.caption(st.session_state["training_notice"])
            st.dataframe([dict(Route=r["id"],**learner.prediction(r,scenario)) for r in scenario["routes"]],hide_index=True,width="stretch")
    with b:
        with st.container(border=True):
            st.subheader("🧠 Remember missing readings")
            st.write("Observe heavy traffic on A, then omit that traffic reading.")
            if st.button("Test memory",width="stretch"):st.session_state["memory_result"]=memory_demo(scenario)
            if "memory_result" in st.session_state:
                demo=st.session_state["memory_result"]
                first=scenario["routes"][0]["id"]
                st.success(f"Remembered traffic on {first}: {demo['after']['routes'][first]['traffic']}. Chosen route: {demo['selected'] or 'none'}.")
                with st.expander("Before and after observations"):
                    st.json(demo)
    with c:
        with st.container(border=True):
            st.subheader("🪜 One task at a time")
            st.write("Follow the delivery through its five ordered tasks.")
            h=st.session_state["hierarchy"]
            if st.button("Next task",disabled=h.status in ("complete","blocked"),width="stretch"):
                h.step();st.rerun()
            if st.button("Reset tasks",width="stretch"):
                st.session_state["hierarchy"]=HierarchicalAgent(scenario);st.rerun()
            for i,task in enumerate(h.TASKS):
                item=h.log[i] if i<len(h.log) else None
                st.write(("✅ " if item and item["status"]!="blocked" else "⛔ " if item else "○ ")+task)
            if h.log:st.caption(h.log[-1]["detail"])

with architectures:
    st.subheader("🧩 Follow the information")
    st.write("Each agent uses a different process to turn delivery information into an action.")
    for i in range(0,len(AGENT_INFO),2):
        columns=st.columns(2)
        for col,(agent_id,name,description) in zip(columns,AGENT_INFO[i:i+2]):
            with col:
                with st.container(border=True):
                    st.subheader(name+" Agent")
                    st.caption(description)
                    image=architecture_image(agent_id,name)
                    st.image(image,width="stretch")
                    st.download_button("Download diagram",image,agent_id+".png","image/png",key="diagram_"+agent_id)
st.divider()
st.caption("Dispatch Lab • Every route tells a different story")
