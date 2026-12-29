"""Draw interface images and architecture diagrams using Python and Pillow."""
from io import BytesIO
from math import cos, sin, pi
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from environment import estimated_time

GREEN = "#245A40"
LIME = "#D5EB8D"
CREAM = "#F5F7EF"
INK = "#23382D"
MUTED = "#63765D"

def font(size, bold=False):
    names = ["C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
             "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)

def png_bytes(image):
    stream = BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()

def centered(draw, xy, text, size=28, fill=INK, bold=False):
    draw.text(xy, text, font=font(size, bold), fill=fill, anchor="mm")

def arrow(draw, points, fill=MUTED, width=4):
    draw.line(points, fill=fill, width=width, joint="curve")
    x, y = points[-1]
    px, py = points[-2]
    dx, dy = x-px, y-py
    length = max(1, (dx*dx+dy*dy)**.5)
    ux, uy = dx/length, dy/length
    draw.polygon([(x, y), (x-ux*15-uy*7, y-uy*15+ux*7),
                  (x-ux*15+uy*7, y-uy*15-ux*7)], fill=fill)

def box(draw, bounds, text, fill="white", text_fill=INK):
    draw.rounded_rectangle(bounds, radius=20, fill=fill, outline="#CBD9BD", width=2)
    x1,y1,x2,y2 = bounds
    lines=text.split("\n")
    for i,line in enumerate(lines):
        centered(draw, ((x1+x2)/2,(y1+y2)/2+(i-(len(lines)-1)/2)*33),line,27,text_fill)

def hero_image():
    image=Image.new("RGB",(1600,410),"#EAF1DD")
    d=ImageDraw.Draw(image)
    d.text((65,40),"DISPATCH LAB",font=font(25,True),fill=GREEN)
    d.text((65,102),"Small routes. Big decisions.",font=font(59,True),fill=GREEN)
    d.text((65,203),"Seven agents. One delivery. Explore every choice.",font=font(28),fill=MUTED)
    d.rounded_rectangle((65,292,450,355),radius=22,fill=GREEN)
    centered(d,(257,323),"PICKUP  →  DOORSTEP",23,LIME,True)
    # Draw a road, a parcel, and a simple robot icon without external assets.
    points=[(1100,305),(1210,305),(1270,220),(1400,220),(1450,95)]
    d.line(points,fill="#C6D6B3",width=44,joint="curve")
    d.line(points,fill=CREAM,width=3,joint="curve")
    d.rounded_rectangle((1030,215,1155,340),radius=30,fill=LIME)
    d.rounded_rectangle((1055,251,1130,306),radius=18,outline=GREEN,width=5)
    d.line((1092,232,1092,251),fill=GREEN,width=5)
    d.ellipse((1085,226,1099,239),fill=GREEN)
    d.ellipse((1072,269,1080,277),fill=GREEN);d.ellipse((1107,269,1115,277),fill=GREEN)
    d.line((1082,291,1104,291),fill=GREEN,width=4)
    d.rounded_rectangle((1360,50,1490,180),radius=32,fill=GREEN)
    d.polygon([(1393,95),(1425,77),(1457,95),(1425,113)],outline=LIME,width=4)
    d.line([(1393,95),(1393,139),(1425,157),(1457,139),(1457,95)],fill=LIME,width=4)
    d.line((1425,113,1425,157),fill=LIME,width=4)
    return png_bytes(image)

DIAGRAM_NODES = {
    "reflex": ("Current perception", "IF-THEN rules", "Match a rule"),
    "model": ("New perception", "Update internal state", "Rules using state"),
    "goal": ("Order and routes", "Deadline goal", "Search route plans"),
    "utility": ("Route factors", "Calculate utility", "Choose highest score"),
    "learning": ("Routes and history", "Learn ETA errors", "Choose learned ETA"),
    "hierarchical": ("Delivery goal", "Create subgoals", "Run the next task"),
    "contextual": ("Collect context", "Interpret conditions", "Apply context rules"),
}

def architecture_image(agent_id, name):
    image=Image.new("RGB",(1500,710),CREAM)
    d=ImageDraw.Draw(image)
    centered(d,(750,48),name+" Agent",34,GREEN,True)
    labels=DIAGRAM_NODES[agent_id]
    for x,label,color in zip([55,570,1085],labels,["white",LIME,"white"]):
        box(d,(x,132,x+360,260),label,color)
    arrow(d,[(415,196),(570,196)])
    arrow(d,[(930,196),(1085,196)])
    box(d,(570,353,930,462),"Selected action",GREEN,"white")
    box(d,(570,553,930,662),"Environment")
    arrow(d,[(1265,260),(1265,308),(750,308),(750,353)])
    arrow(d,[(750,462),(750,553)])
    arrow(d,[(570,609),(235,609),(235,260)])
    d.text((270,507),"New perception",font=font(24),fill=MUTED)
    if agent_id=="learning":
        arrow(d,[(930,609),(1465,609),(1465,95),(750,95),(750,132)])
        d.text((977,550),"Delivery feedback",font=font(23),fill=MUTED)
    if agent_id=="model":
        arrow(d,[(835,132),(835,99),(665,99),(665,132)])
        centered(d,(749,85),"Previous state",19,MUTED)
    return png_bytes(image)

def route_image(scenario, selected=None):
    routes=scenario["routes"]
    height=max(320,125+90*len(routes))
    image=Image.new("RGB",(1200,height),"#EEF2E5")
    d=ImageDraw.Draw(image)
    for x in range(0,1200,60):d.line((x,0,x,height),fill="#E4EAD8")
    for y in range(0,height,60):d.line((0,y,1200,y),fill="#E4EAD8")
    left,right,cy=85,1115,height/2
    colors=["#759864","#5F9883","#B99262","#8283A9"]
    for i,r in enumerate(routes):
        y=70+i*(height-140)/max(1,len(routes)-1)
        color="#B6C0AD" if r["closed"] else colors[i%len(colors)]
        points=[(left,cy),(275,y),(925,y),(right,cy)]
        d.line(points,fill=color,width=11 if r["id"]==selected else 5,joint="curve")
        d.rounded_rectangle((425,y-31,775,y+31),radius=15,fill="white",outline="#D6E1C7",width=2)
        label=f"{r['id']}   {r['distance']:g} km   {estimated_time(r,scenario):g} min"
        centered(d,(600,y-9),label,24,GREEN,True)
        centered(d,(600,y+18),"CLOSED" if r["closed"] else r["traffic"].upper()+" TRAFFIC",16,MUTED)
    for x,label in [(left,"PICKUP"),(right,"CUSTOMER")]:
        d.ellipse((x-25,cy-25,x+25,cy+25),fill=GREEN,outline="white",width=5)
        centered(d,(x,cy),"●",22,LIME)
        centered(d,(x,cy+46),label,17,GREEN,True)
    return png_bytes(image)

def save_diagrams(folder):
    from agents import AGENT_INFO
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    for agent_id,name,_ in AGENT_INFO:
        (folder/(agent_id+".png")).write_bytes(architecture_image(agent_id,name))
