"""Equity derivatives training portfolio by Milen Yadav.
Standalone Python 3.9+ desktop. Tkinter required for GUI. Optional --build needs index.html.
--test checks the synthetic examples. --build refreshes the embedded data.
"""
from pathlib import Path
import json, sys

CAUSES=["Missed adjustment","Manual booking","Stale mapping","Cash investigation",
        "Missing confirmation","Lifecycle processing","Duplicate feed","Under review"]

from math import sqrt, exp, log, erf, pi
from copy import deepcopy
from collections import Counter
from datetime import datetime, timedelta

# Fixed scenario inputs, continuously compounded annual rates.
RATE, YIELD, VOL, YEARS = .04, .015, .25, .5
MODEL = ("European proxy • 6 months • vol 25% • rate 4% • yield 1.5%. "
         "Scenario spot also serves as model spot. Position Greeks include signed units. "
         "Vega per vol point, theta per calendar day, gamma per $1. No premium in expiry payoff.")

def greeks(t):
    """Black-Scholes-Merton for vanilla options. No American exercise premium."""
    S,K=t["Spot scenario"],t["Strike"]
    n=t["Units"]*(1 if t["Side"]=="Buy" else -1)
    z=1 if t["Type"]=="Call" else -1
    r,q,v,T=RATE,YIELD,VOL,YEARS
    def N(x):
        return (1+erf(x/sqrt(2)))/2
    a,b=exp(-q*T),exp(-r*T)
    d1=(log(S/K)+(r-q+v*v/2)*T)/(v*sqrt(T))
    d2=d1-v*sqrt(T)
    phi=exp(-d1*d1/2)/sqrt(2*pi)
    delta=z*a*N(z*d1)
    theta=-S*a*phi*v/(2*sqrt(T))+q*S*delta-z*r*K*b*N(z*d2)
    return {"MTM":round(n*(S*delta-z*K*b*N(z*d2)),2),
            "Delta":round(n*delta,4),"Gamma":round(n*a*phi/(S*v*sqrt(T)),4),
            "Vega / pt":round(n*S*a*phi*sqrt(T)/100,2),
            "Theta / day":round(n*theta/365,2)}

# Fictional event dates. Clock starts 18 June 2026 at 09:00 London.
DATES=[
 ("18 Jun","18 Jun","—","Split effective"),
 ("16 Jun","17 Jun","18 Jun","TRS dividend due"),
 ("—","18 Jun","22 Jun","Merger effective"),
 ("18 Jun","18 Jun","23 Jun","Spin-off effective"),
 ("10 Jun","22 Jun","22 Jun","Election confirmed / funding cut-off"),
 ("18 Jun","18 Jun","25 Jun","Special dividend adjustment")]
def calendar(rows,minutes):
    now=datetime(2026,6,18,9)+timedelta(minutes=minutes)
    lines=["SIMULATED EVENTS  •  "+now.strftime("%d %b %Y %H:%M London"),
           "ID         Event                  Ex       Effective Pay"]
    for r in rows[:6]:
        ex,eff,pay,note=r["dates"]
        lines.append(f'{r["id"]:11}{r["event"]:23}{ex:9}{eff:10}{pay}   {note}')
    lines+=["","INTRADAY DEADLINES  •  18 JUN 2026"]
    for r in sorted((x for x in rows if x["deadline"] is not None),key=lambda x:x["deadline"]):
        time=(datetime(2026,6,18,9)+timedelta(minutes=r["deadline"])).strftime("%H:%M")
        left=r["deadline"]-minutes
        lines.append(f'{time}   {r["id"]}   {r["event"]}   {left:+} min remaining   {r["status"]}')
    return "\n".join(lines)

def priority(r,minutes=0):
    if r["status"] in ("Matched","Resolved"):return "Clear","Checks agree"
    if r["status"]=="Recheck" and not compare(r):return r["severity"],"Pending verification"
    if r.get("links"):return "Critical","Linked settlement obligations"
    if r["deadline"] is not None and r["deadline"]-minutes<=15:return "Critical","Deadline within 15 min or overdue"
    gap=abs(r["control"].get("Delta",0)-r["feed"].get("Delta",0))
    if gap>=1000:return "Critical",f"Delta gap {gap:,.2f} shares exceeds demo limit (≥1,000)"
    if r["urgent"]:return "Critical",r["event"]+" • preset priority"
    if r["age"]+minutes>=180:return "Critical","Outstanding ≥ 180 min"
    return "High","Unresolved discrepancy"

def metrics(rows):
    stp=sum(r["route"]=="Automatic" and not r["initial"] for r in rows)
    manual=sum(r["route"]=="Manual" for r in rows)
    clean=sum(not r["initial"] for r in rows)
    n=len(rows)
    recurring=Counter(k for r in rows for k in r["initial"])
    return "\n".join([f"STP proxy   {stp}/{n} ({100*stp/n:.1f}%)",
        "Automatic route and clean first pass. Simulated routing only.",
        f"Manual routes   {manual}   |   First-pass matches   {clean}/{n}",
        f"Resolved   {sum(r['status']=='Resolved' for r in rows)}",
        "", "Recurring failed checks (one trade can fail several)"]+
        [f"{k}   {v}" for k,v in recurring.most_common() if v>1]+
        ["","Selected root causes"]+[f"{k}   {v}" for k,v in Counter(r["cause"] for r in rows if r["cause"]).items()])

# Shared inputs and internal allocation are not counterparty confirmation fields.
CONTEXT={"Spot scenario","Price gain","Financing","Book"}
def terms(t):
    return {k:v for k,v in t.items() if k not in CONTEXT}

def compare(r):
    issues = []
    if not r["confirmation"]:
        issues.append("Missing confirmation")
    for source, target in [("expected","booking"),("expected","confirmation"),
                           ("control","feed")]:
        if not r[target]:
            if target!="confirmation": issues.append("Missing "+target)
            continue
        for field, value in r[source].items():
            if target=="confirmation" and field in CONTEXT:continue
            if r[target].get(field) != value:
                issues.append(field + " / " + target)
    return issues

def controls(t):
    q=t["Units"]
    if "Strike" in t:
        direction=1 if t["Side"]=="Buy" else -1
        kind=1 if t["Type"]=="Call" else -1
        return {**greeks(t),**({"LDN units":q if t["Book"]=="LDN" else 0,"NYC units":q if t["Book"]=="NYC" else 0} if "Book" in t else {}),"Strike × units":q*t["Strike"],"Scenario payoff":direction*q*max(0,kind*(t["Spot scenario"]-t["Strike"]))}
    if "Dividend/share" in t:
        return {"Dividend":q*t["Dividend/share"],"Reset cash":q*t["Dividend/share"]+t["Price gain"]-t["Financing"]}
    if "New shares/unit" in t:
        return {"New shares":q*t["New shares/unit"],"Cash component":q*t["Cash/unit"]}
    if "Child ratio" in t:
        return {"Child shares":q*t["Child ratio"]}
    if "Rights ratio" in t:
        return {"New shares":q*t["Rights ratio"],"Subscription":-q*t["Rights ratio"]*t["Issue price"]}
    return {}

def portfolio():
    rows=[]
    def add(event,product,original,hint,trace,adjust=None,wrong=None,fix="",cash=None,observed=None,due=None,critical=False,missing=False):
        i=len(rows)+1
        old={"Currency":"USD","Counterparty":"Dealer A",**original}
        target={**old,**(adjust or {})}
        booked={**target,**(wrong or {})}
        confirm={} if missing else terms(target)
        control={**controls(target),**(cash or {})}
        feed={**controls(booked),**(observed if observed is not None else cash or {})}
        errors=[k+" / booking" for k in target if target[k]!=booked[k]]
        if missing:errors.append("Missing confirmation")
        errors.extend(k+" / feed" for k in control if control[k]!=feed.get(k))
        rows.append(dict(id=f"EQ-{i:03}",event=event,product=product,corporate=i<=6,original=old,expected=target,
            booking=booked,confirmation=confirm,control=control,feed=feed,start=dict(booking=booked,feed=feed),
            initial=errors,age=10+(i*11)%130,deadline=due,urgent=critical,category=event,trace=trace,hint=hint,
            eligible=bool(fix),verified=fix,cause="",status="Open" if errors else "Matched",history=[],reviewed=False))
    def call(symbol,q,k,spot):
        return dict(Underlying=symbol,Units=q,Type="Call",Side="Buy",Strike=k,**{"Spot scenario":spot})
    add("Stock split","OTC call",call("AAPL",1000,180,200),
        "CA-01 · 2-for-1 split. Double units and halve strike. The comparable scenario spot moves from 200 to 100.",
        "Adjustment queue missed the effective event. Dealer confirms the adjusted terms. Strike × units stays at $180,000 and gross scenario payoff stays at $20,000.",
        {"Units":2000,"Strike":90,"Spot scenario":100},{"Units":1000,"Strike":180},"Missed adjustment",critical=True)
    add("Ordinary dividend","Equity TRS",dict(Underlying="SPY",Units=1000,**{"Price gain":25000,"Financing":6000,"Dividend/share":0}),
        "CA-02 · The return receiver is entitled to $4 per unit. Price gain excludes income. Reset = price gain + dividend − financing.",
        "The ledger shows $19,000. Expected $23,000. Check entitlement and payment evidence with settlements before closure.",
        {"Dividend/share":4},observed={"Dividend":0,"Reset cash":19000},due=30)
    add("Merger","Equity forward",dict(Underlying="ALP",Units=2000,Deliverable="ALP",**{"New shares/unit":0,"Cash/unit":0}),
        "CA-03 · For each ALP share deliver 0.5 BRV shares plus $8 cash. The original ALP identifier remains for audit.",
        "Stale mapping retained the old deliverable. Confirmed replacement basket is 1,000 BRV plus $16,000. Gross components only.",
        {"Deliverable":"BRV + USD","New shares/unit":.5,"Cash/unit":8},{"Deliverable":"ALP","New shares/unit":0,"Cash/unit":0},"Stale mapping",critical=True)
    add("Spin-off","Listed call",dict(Underlying="PARENT",Units=2000,**{"Child ratio":0}),
        "CA-04 · The simulated exchange notice adds one CHILD share per four PARENT shares to the exercise deliverable.",
        "Adjustment queue missed the child leg. Preserve parent units and add 500 child shares on exercise.",
        {"Child ratio":.25},{"Child ratio":0},"Missed adjustment")
    add("Rights issue","Equity TRS",dict(Underlying="WEST",Units=5000,**{"Rights ratio":0,"Issue price":0}),
        "CA-05 · The confirmed election requires one new share per five existing units at $12. The receiver funds subscription.",
        "Expected 1,000 new shares and $12,000 payable. Obtain funding and election processing evidence before closure.",
        {"Rights ratio":.2,"Issue price":12},observed={"New shares":0,"Subscription":0},due=15)
    add("Special dividend","OTC call",call("NORTH",1000,100,115),
        "CA-06 · This contract specifies a $5 strike reduction for a $5 special distribution. Compare at an ex-event spot of $110.",
        "Adjustment queue missed the strike change. The contract notice governs this example. Ordinary dividends do not automatically trigger this rule.",
        {"Strike":95,"Spot scenario":110},{"Strike":100},"Missed adjustment")
    add("Strike error","OTC call",call("NVDA",10000,140,160),"Ticket and confirmation agree on $140.","Manual booking log shows strike $150. Gross expiry payoff gap is $100,000.",wrong={"Strike":150},fix="Manual booking",critical=True)
    def issue(name,product,sym,q,k,v,w,note,due=None):
        add(name,product,dict(Underlying=sym,Units=q),note,"External evidence outstanding. Record an owner and next check time.",cash={k:v},observed={k:w},due=due,critical=True)
    issue("Knock-out","Barrier call","MSFT",10000,"Live units",0,10000,"Approved observation 157 exceeds inclusive upper barrier 150. Zero rebate. Check stale risk and downstream closure.")
    issue("Exercise","OTC call","AMZN",5000,"Exercise cash",100000,0,"Cash exercise confirmed. 5,000 × (210 fixing − 190 strike). Verify payment.",45)
    issue("Assignment","Listed call","AMD",500,"Shares owed",500,0,"Assigned short call. Deliver 500 shares against $60,000 at strike 120. Check available stock and linked incoming deliveries.",20)
    issue("Premium fail","OTC put","IBM",800,"Premium cash",-2400,0,"Premium payable $3 per unit. Instruction unmatched. Check settlement status before reissuing.",15)
    issue("Duplicate position","OTC call","NVDA",10000,"Risk copies",1,2,"One booking appears twice in risk. Check trade identifiers and feed replay history.")
    add("Novation","OTC call",call("META",500,300,320),"N13 · All consents recorded. Dealer B replaces Dealer A.","Stale mapping retained Dealer A. Verify downstream exposure allocation.",{"Counterparty":"Dealer B"},{"Counterparty":"Dealer A"},"Stale mapping")
    add("Missing confirmation","OTC call",call("NVDA",1000,140,160),"No confirmation received.","Request confirmation and check disputed terms.",missing=True)
    issue("Collateral","Equity TRS","BASKET",1000,"Collateral received",150000,125000,"Dedicated netting set. Agreed call $150,000. Verify $25,000 shortfall with collateral operations.",60)
    add("Wrong book","OTC call",dict(call("NVDA",2000,140,160),Book="LDN"),
        "Allocation AL16 assigns 2,000 units to LDN. Check book-level exposure, even if firm-wide risk nets correctly.",
        "Stale mapping routed the trade to NYC. Allocation record and desk sign-off support LDN.",
        adjust={"Book":"LDN"},wrong={"Book":"NYC"},fix="Stale mapping",critical=True)
    issue("Incoming fail","Equity hedge","AMD",400,"Shares received",400,0,
          "400 incoming AMD delayed. Inventory 100. EQ-018 needs 200 first, EQ-010 then needs 500. With no receipt the combined shortfall is 600. Even on receipt, source another 200.",10)
    issue("Linked delivery","Equity hedge","AMD",200,"Available units",200,100,
          "EQ-017 supplies 400 shares. 100 available now. Reserve 200 for this earlier delivery and review EQ-010 separately. Escalate stock sourcing.",12)
    issue("Exercise election","Listed put","IBM",600,"Election received",1,0,
          "Exercise instruction outstanding. Confirm intent, broker deadline and auto-exercise rules before acting.",25)
    add("Direction error","OTC put",dict(call("META",3000,310,295),Type="Put"),
        "Original execution is long put. Check the sign of Delta and Vega.",
        "Manual booking log shows Sell. Desk and confirmation agree Buy.",wrong={"Side":"Sell"},fix="Manual booking",critical=True)
    add("Scheduled reset","Equity TRS",{"Underlying":"SPY","Units":2000,"Price gain":12000,"Financing":4000,"Dividend/share":0},
        "Reset notice shows a $12,000 price gain and $4,000 financing due. Verify the reset against the cash ledger.",
        "Only $6,000 received. Ask settlements for payment evidence.",observed={"Dividend":0,"Reset cash":6000},due=45)
    for i in range(279):
        q=100*(1+i%25)
        k=80+i%95
        t=call(["META","MSFT","NVDA","AAPL","AMD","IBM","SPY"][i%7],q,k,k+(-5 if i%3==0 else 10))
        if i%2:t["Type"]="Put"
        if i%5==0:t["Side"]="Sell"
        add("Routine check",("Listed " if i%3 else "OTC ")+t["Type"].lower(),t,"Synthetic matched option.","No pending event.")
    for i,r in enumerate(rows,1):
        r["execution"]=terms(r["original"])
        r["preRisk"]=controls(r["original"]) if i in (1,6) else {}
        r["dates"]=DATES[i-1] if i<=6 else None
        r["route"]="Manual" if i%20==0 or i in (7,16) else "Automatic"
        r["links"]=[f"EQ-{j:03}" for j in (10,17,18) if j!=i] if i in (10,17,18) else []
        r["start"]=deepcopy(r["start"])
        r["initial"]=compare(r)
        r["severity"],r["reason"]=priority(r)
        r["refresh"]=controls(r["expected"]) if r["eligible"] else {}
    return rows

def record(r,msg):
    r["history"].append(datetime.now().isoformat(timespec="seconds")+"  "+msg)

def advance(r):
    s=r["status"]
    if s in ("Matched","Resolved","Awaiting reply"):
        return
    if s in ("Open","Escalated"):
        new="Investigating"
    elif s=="Investigating":
        if not r["reviewed"] or not r["cause"]:
            return
        if r["eligible"] and r["cause"]!=r["verified"]:
            record(r,"Cause does not match capture log. Check evidence.")
            return
        new="Proposed" if r["eligible"] else "Awaiting reply"
    elif s=="Proposed":
        if not r["eligible"] or terms(r["expected"])!=r["confirmation"]:
            return
        new="Approved"
        record(r,"Simulated independent checker accepted documented terms.")
    elif s=="Approved":
        if not r["eligible"] or terms(r["expected"])!=r["confirmation"]:
            return
        r["booking"]=deepcopy(r["expected"])
        r["feed"].update(controls(r["booking"]))
        record(r,"Simulated booking updated and linked measures refreshed.")
        new="Recheck"
    elif s=="Recheck":
        if compare(r):
            record(r,"Recheck failed. Keep open.")
            return
        new="Resolved"
    else:
        return
    r["status"]=new
    if new=="Resolved":r["severity"],r["reason"]=priority(r)
    record(r,new)

def display(v):
    if v is None: return "Missing"
    if isinstance(v,(int,float)): return f"{v:,.4f}".rstrip("0").rstrip(".")
    return str(v)

def detail(r):
    t,b,c=r["expected"],r["booking"],r["confirmation"]
    lines=[r["id"]+"  /  "+r["product"]+"  /  "+r["status"],r["event"]+"  •  "+r["route"],
           r["severity"]+"  /  "+r["reason"],r["hint"],"",
           "TRADE RECONCILIATION   •   desk perspective",
           "Execution = as traded. Expected = after applicable events.",
           "Compare current internal and counterparty records with expected terms.","",
           f"{'Field':18}{'Execution':14}{'Expected':14}{'Internal':14}Counterparty",
           f"{'':18}{'record':14}{'current':14}{'record':14}record"]
    for k,v in terms(t).items():
        flag="!" if v!=b.get(k) or v!=c.get(k) else " "
        lines.append(f"{flag}{k:17}{display(r['execution'].get(k)):14}{display(v):14}{display(b.get(k)):14}{display(c.get(k))}")
    for k in t:
        if k in CONTEXT:
            if k=="Book":
                lines.append(f"Internal allocation • expected {t[k]} / booked {b[k]}")
            else:lines.append(f"Scenario input • {k} = {display(t[k])} USD")
    lines+=["","DOWNSTREAM RECONCILIATION  •  gap = feed less expected",
            f"{'Control':21}{'Expected':16}{'Risk / cash':16}Gap"]
    for k,v in r["control"].items():
        w=r["feed"].get(k)
        name={"Vega / pt":"Vega / vol point","Scenario payoff":"Expiry payoff"}.get(k,k)
        lines.append(f"{'!' if v!=w else ' '}{name:20}{display(v):16}{display(w):16}{display(w-v) if w is not None else 'Missing'}")
    if r["preRisk"]:
        lines+=["","EVENT CHECK   •   modelled positions, not booking changes",
                f"{'Control':21}{'Pre-event':16}Post-event"]
        for k,v in r["preRisk"].items():
            lines.append(f"{k:21}{display(v):16}{display(r['control'][k])}")
    if "Strike" in t:lines+=["",MODEL]
    if r["id"]=="EQ-016":
        lines+=["Book allocation: expected LDN / currently "+b["Book"],
                "Firm-wide MTM may match despite incorrect book-level exposure."]
    if r["links"]:lines+=["Linked trades: "+", ".join(r["links"])]
    if r["dates"]:lines+=["Ex / effective / pay: "+" • ".join(r["dates"][:3])]
    lines+=["Cause: "+(r["cause"] or "Unassigned")]
    lines+=["","CHECKS",", ".join(compare(r)) or "All checks agree"]
    if r["initial"] and not r["eligible"]:
        lines.append("External review required. No automatic amendment.")
    lines+=["","HISTORY"]+r["history"]
    if r["status"] in ("Recheck","Resolved"):
        lines+=["Original breaks: "+", ".join(r["initial"])]
    return "\n".join(lines)

def evidence(r):
    out=["SIMULATED RECORDS   /   "+r["id"],r["hint"],r["trace"]]
    for name,source in [("EXECUTION RECORD • as traded",r["execution"]),
                        ("EXPECTED CURRENT TERMS • derived",terms(r["expected"])),
                        ("INTERNAL RECORD • before investigation",terms(r["start"]["booking"])),
                        ("INTERNAL RECORD • current",terms(r["booking"])),
                        ("COUNTERPARTY RECORD • current, desk perspective",r["confirmation"])]:
        out.extend(["",name]+[f"{k:20} {display(v)}" for k,v in source.items()])
        if not source:out.append("Outstanding")
    return "\n".join(out+["","AMENDMENT AND REVIEW LOG"]+r["history"])

def changes(r):
    lines=[r["id"]+"   /   "+r["status"],"","Booking changes relative to current expected terms"]
    for k,v in r["expected"].items():
        old=r["start"]["booking"][k]
        if old!=v:
            lines.append(f"{k}: {display(old)} → {display(r['booking'][k])}   Expected {display(v)}")
    lines+=["","Signed discrepancies • feed less expected",f"{'CONTROL':19}{'ORIGINAL GAP':19}CURRENT GAP"]
    for k,v in r["control"].items():
        a,b=r["start"]["feed"].get(k),r["feed"].get(k)
        lines.append(f"{k:19}{display(None if a is None else a-v):19}{display(None if b is None else b-v)}")
    return "\n".join(lines+["","Original: "+(", ".join(r["initial"]) or "Matched"),
                "Current: "+(", ".join(compare(r)) or "Checks agree"),""]+r["history"])

def app():
    import tkinter as tk
    from tkinter import ttk, simpledialog, filedialog, messagebox
    root=tk.Tk()
    root.title("ATLAS | Equity derivatives V4")
    root.geometry(f"{min(1420,root.winfo_screenwidth()-32)}x{min(850,root.winfo_screenheight()-100)}")
    bg,panel,fg,mint="#0d1824","#172838","#e6eef7","#62dfc6"
    root.configure(bg=bg)
    rows=portfolio()
    lookup={r["id"]:r for r in rows}
    style=ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview",background=panel,fieldbackground=panel,foreground=fg,rowheight=27)
    style.configure("Treeview.Heading",background="#27445a",foreground=fg)
    style.map("Treeview",background=[("selected","#345a76")])
    def label(text,size=11,color=mint):
        w=tk.Label(root,text=text,font=("Consolas",size,"bold"),bg=bg,fg=color,anchor="w")
        w.pack(fill="x",padx=14,pady=2)
        return w
    label("Personal Project by Milen Yadav")
    label("ATLAS  /  EQUITY DERIVATIVES     •     TRADE SUPPORT   V4",18,fg)
    stats=label("")
    bar=tk.Frame(root,bg=bg)
    bar.pack(fill="x",padx=14,pady=5)
    search=tk.StringVar()
    tk.Label(bar,text="Find trade",bg=bg,fg=fg).pack(side="left")
    ttk.Entry(bar,textvariable=search,width=20).pack(side="left",padx=6)
    def dropdown(values):
        w=ttk.Combobox(bar,values=values,state="readonly",width=17)
        w.current(0)
        w.pack(side="left",padx=3)
        w.bind("<<ComboboxSelected>>",lambda e:refresh())
        return w
    prod=dropdown(["All products"]+sorted(set(r["product"] for r in rows)))
    state=dropdown(["All trades","Corporate actions","Linked trades","Outstanding","Critical","Resolved","Escalated","Awaiting reply","Matched"])
    order=dropdown(["Trade ID","Priority","Oldest first"])
    clock=[0]
    def popup(title,body):
        win=tk.Toplevel(root)
        win.title(title)
        win.geometry("720x510")
        out=tk.Text(win,bg=panel,fg=fg,font=("Consolas",11),wrap="word",padx=15,pady=12)
        scroll=ttk.Scrollbar(win,command=out.yview)
        scroll.pack(side="right",fill="y")
        out.configure(yscrollcommand=scroll.set)
        out.pack(fill="both",expand=True)
        out.insert("1.0",body)
        out.configure(state="disabled")
    def review():
        r=current()
        if not r:return
        if not r["reviewed"]:
            r["reviewed"]=True
            record(r,"Evidence opened")
        popup("Evidence",evidence(r))
        show()
    def choose(event):
        r=current()
        if r and r["status"] in ("Investigating","Awaiting reply"):
            r["cause"]=cause.get()
            record(r,"Cause selection: "+cause.get())
            show()
    tools=tk.Frame(root,bg=bg)
    tools.pack(fill="x",padx=14,pady=2)
    ttk.Button(tools,text="Review evidence",command=review).pack(side="left",padx=4)
    ttk.Button(tools,text="Before / after",command=lambda:current() and popup("Reconciliation",changes(current()))).pack(side="left")
    cause=ttk.Combobox(tools,width=21,values=CAUSES,state="disabled")
    cause.pack(side="left",padx=6)
    cause.bind("<<ComboboxSelected>>",choose)
    ttk.Button(tools,text="Event calendar",command=lambda:popup("Calendar",calendar(rows,clock[0]))).pack(side="left")
    ttk.Button(tools,text="STP & breaks",command=lambda:popup("Control metrics",metrics(rows))).pack(side="left")
    pane=tk.PanedWindow(root,bg=bg,sashwidth=8,height=350)
    left=tk.Frame(pane)
    pane.add(left,width=min(620,int(root.winfo_screenwidth()*0.46)))
    cols={"ID":65,"Product":95,"Asset":72,"Units":65,"Event":125,"Age":50,"Status":100}
    tree=ttk.Treeview(left,columns=list(cols),show="headings",selectmode="browse")
    for k,width in cols.items():
        tree.heading(k,text=k)
        tree.column(k,width=width,minwidth=34)
    for tag,color in [("Critical","#ff928a"),("High","#ffcc80"),("Clear",mint)]:
        tree.tag_configure(tag,foreground=color)
    scroll=ttk.Scrollbar(left,command=tree.yview)
    scroll.pack(side="right",fill="y")
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(fill="both",expand=True)
    right=tk.Frame(pane)
    pane.add(right)
    box=tk.Text(right,font=("Consolas",10),bg=panel,fg=fg,padx=10,pady=10,wrap="none",width=80)
    sb=ttk.Scrollbar(right,command=box.yview)
    sb.pack(side="right",fill="y")
    box.configure(yscrollcommand=sb.set)
    horizontal=ttk.Scrollbar(right,orient="horizontal",command=box.xview)
    horizontal.pack(side="bottom",fill="x")
    box.configure(xscrollcommand=horizontal.set)
    box.pack(fill="both",expand=True)
    box.tag_configure("bad",foreground="#ffac91")
    actions=tk.Frame(root,bg=bg)
    actions.pack(side="top",fill="x",padx=12,pady=6)
    def current():
        return lookup[tree.selection()[0]] if tree.selection() else None
    def show(event=None):
        r=current()
        box.configure(state="normal")
        box.delete("1.0","end")
        for line in (detail(r) if r else "No matching trades").splitlines():
            import textwrap
            width=max(65,box.winfo_width()//9)
            if len(line)>width and "   " not in line:line=textwrap.fill(line,width)
            box.insert("end",line+"\n","bad" if line.startswith("!") else "normal")
        if r and r["deadline"] is not None:
            box.insert("end",f'Cut-off in {r["deadline"]-clock[0]} min (negative = overdue)')
        box.configure(state="disabled")
        box.yview_moveto(0)
        cause.set((r["cause"] or "Select root cause") if r else "")
        cause.configure(state="readonly" if r and r["status"] in ("Investigating","Awaiting reply") else "disabled")
        names={"Open":"Investigate","Escalated":"Investigate","Investigating":"Propose fix" if r and r["eligible"] else "Request review",
               "Proposed":"Simulate approval","Approved":"Apply fix","Recheck":"Recheck and close"}
        s=r["status"] if r else ""
        go.configure(text=names.get(s,"No action"),state="normal" if s in names else "disabled")
    def refresh(*args):
        for r in rows:
            r["severity"],r["reason"]=priority(r,clock[0])
        old=current()
        oldid=old["id"] if old else ""
        tree.delete(*tree.get_children())
        active=[r for r in rows if r["status"] not in ("Matched","Resolved")]
        total=sum(bool(r["initial"]) for r in rows)
        crit=sum(r["severity"]=="Critical" for r in active)
        stats.config(text=f"300 trades    {300-total} matched    {len(active)} outstanding    {crit} critical    {total-len(active)} resolved ({(total-len(active))/total:.0%})    +{clock[0]} min")
        def sortkey(r):
            age=-r["age"] if r["status"] not in ("Matched","Resolved") else 0
            if order.get()=="Priority":return ({"Critical":0,"High":1,"Clear":2}[r["severity"]],age)
            if order.get()=="Oldest first":return (0,age)
            return (0,0)
        for r in sorted(rows,key=sortkey):
            s=r["status"]
            pending=s not in ("Matched","Resolved")
            f=state.get()
            if prod.current() and prod.get()!=r["product"]:continue
            if not (f=="Corporate actions" and r["corporate"] or f=="Linked trades" and r["links"] or f=="Escalated" and pending and r.get("escalated")) and f not in ("All trades",s) and not (pending and f in ("Outstanding",r["severity"])):continue
            if search.get().lower() not in str([r["id"],r["product"],r["expected"],r["event"],r["initial"]]).lower():continue
            b=r["booking"]
            issue=(compare(r) or ["Recheck" if pending else "Clear"])[0].split(" /")[0]
            tree.insert("","end",iid=r["id"],values=(r["id"],r["product"],b["Underlying"],display(b["Units"]),r["event"] if pending else issue,
                        str(r["age"]+clock[0])+"m" if pending else "—",s),tags=(r["severity"] if pending else "Clear",))
        ids=tree.get_children()
        if ids:
            chosen=oldid if oldid in ids else ids[0]
            tree.selection_set(chosen)
            tree.see(chosen)
        show()
    def step():
        r=current()
        if not r:return
        if r["status"]=="Investigating":
            if not r["reviewed"]:return review()
            if not r["cause"] or (r["eligible"] and r["cause"]!=r["verified"]):
                return messagebox.showinfo("Evidence check","Select a root cause consistent with the simulated log. Use Under review if unknown.")
        advance(r)
        if r["status"]=="Resolved":
            popup("Verified • "+r["id"],changes(r))
        refresh()
    def note(escalate=False):
        r=current()
        if not r or r["status"] in ("Matched","Resolved"):return
        msg=simpledialog.askstring("Internal simulation","Owner, supporting evidence and next check time")
        if msg and msg.strip():
            record(r,("Escalated: " if escalate else "Note: ")+msg)
            if escalate:r["escalated"]=True
            if escalate and r["status"] in ("Open","Investigating"):r["status"]="Escalated"
            refresh()
    def tick():
        clock[0]+=15
        refresh()
    def export():
        name=filedialog.asksaveasfilename(defaultextension=".json",initialfile="Equity_V4_session.json")
        if name:
            Path(name).write_text(json.dumps(dict(minutes=clock[0],trades=rows),indent=2),encoding="utf-8")
    def links():
        popup("Settlement dependencies","AMD • linked deliveries in deadline order\n\n"+"\n\n".join(r["id"]+"  "+r["hint"] for r in rows if r["links"]))
    def button(name,fn,color="#294963"):
        w=tk.Button(actions,text=name,command=fn,bg=color,fg="white",padx=10,pady=6,relief="flat")
        w.pack(side="left",padx=3)
        return w
    go=button("Investigate",step,"#126652")
    button("Escalate",lambda:note(True),"#913f49")
    button("Add note",note)
    button("+15 min",tick)
    button("Linked trades",links)
    button("Export session",export)
    label("SIMULATION   •   Synthetic feeds & approvals   •   Red = critical   •   Export before closing",10).pack_configure(side="bottom")
    pane.pack(fill="both",expand=True,padx=12)
    tree.bind("<<TreeviewSelect>>",show)
    search.trace_add("write",refresh)
    refresh()
    root.mainloop()



def test(rows):
    a=deepcopy(rows[0])
    assert a["execution"]["Units"]==1000 and a["expected"]["Units"]==2000
    assert "Spot scenario" not in a["confirmation"] and "Book" not in rows[15]["confirmation"]
    a["confirmation"]["Strike"]=180
    assert "Strike / confirmation" in compare(a)
    a.update(status="Proposed")
    advance(a)
    assert a["status"]=="Proposed"
    assert len(rows)==len({r["id"] for r in rows})==300
    assert sum(bool(r["initial"]) for r in rows)==21
    assert rows[1]["control"]["Reset cash"]==23000
    assert rows[2]["control"]["New shares"]==1000
    assert rows[3]["control"]["Child shares"]==500
    assert rows[4]["control"]["Subscription"]==-12000
    assert rows[5]["control"]["Scenario payoff"]==15000
    assert rows[0]["control"]["MTM"]==controls(rows[0]["original"])["MTM"]
    assert priority(rows[1],15)[0]=="Critical"
    for r in deepcopy(rows):
        detail(r); evidence(r); changes(r)
        if not r["initial"]:continue
        advance(r); advance(r)
        assert r["status"]=="Investigating"
        r.update(reviewed=True,cause=r["verified"] or "Under review")
        for _ in range(4):advance(r)
        assert r["status"]==("Resolved" if r["eligible"] else "Awaiting reply")
        assert bool(compare(r))!=r["eligible"]
    sample=deepcopy(rows[0])
    advance(sample)
    sample.update(reviewed=True,cause="Missed adjustment")
    for _ in range(3):advance(sample)
    sample["feed"]["Delta"]=0
    advance(sample)
    assert sample["status"]=="Recheck"
    assert rows[15]["feed"]["NYC units"]==2000
    assert rows[16]["links"]==["EQ-010","EQ-018"]
    print("300 records checked",Counter(r["severity"] for r in rows))

if __name__=="__main__":
    rows=portfolio()
    if "--test" in sys.argv:test(rows)
    elif "--build" in sys.argv:
        page=Path(__file__).with_name("index.html")
        text=page.read_text(encoding="utf-8")
        start=text.index("const seed=")
        end=text.index("\n",start)
        raw=json.dumps(rows,separators=(",",":")).replace("<","\\u003c")
        page.write_text(text[:start]+"const seed="+raw+", causes="+json.dumps(CAUSES)+text[end:],encoding="utf-8")
    else:app()
