"""
Merchant dataset for the category classifier.

KNOWN      brand names and shop types, used for training and validation.
CHALLENGE  hand-written merchants that never appear in KNOWN. Used once, for the final score.

The names are real or realistic; the noise that surrounds them in bank messages is synthetic.
"""

import random

from app import categories as c

KNOWN: dict[str, str] = {
    c.FOOD: """swiggy;zomato;dominos pizza;mcdonalds;kfc;starbucks;burger king;pizza hut;subway;cafe coffee day;chaayos;
haldirams;barbeque nation;faasos;behrouz biryani;box8;eatsure;wow momo;theobroma;natural ice cream;baskin robbins;
paradise biryani;saravana bhavan;chai point;third wave coffee;blue tokai coffee;krispy kreme;taco bell;bikanervala;
udupi restaurant;sagar ratna;annapurna tiffins;royal bakery;sai ram tiffin centre;punjabi dhaba;hotel shree krishna restaurant;
chai tapri;tea stall;juice corner;fresh juice centre;sweet house;mithai shop;family restaurant;biryani house;fast food corner;
south indian mess;ice cream parlour;coffee house;the cake shop;momos point;canteen;food court;pani puri stall;veg restaurant;
dosa plaza;kathi rolls;andhra mess;lassi shop;bar and kitchen;bakers and confectioners""",
    c.GROCERIES: """bigbasket;blinkit;zepto;swiggy instamart;dmart;jiomart;reliance fresh;reliance smart;more supermarket;
spencers;natures basket;star bazaar;ratnadeep supermarket;licious;country delight;milkbasket;freshtohome;heritage fresh;
nandini milk parlour;amul parlour;mother dairy;raj kirana store;lakshmi provision store;general store;sri balaji kirana;
vegetable vendor;fruit shop;fruits and vegetables;milk dairy;super bazaar;supermarket;mini mart;chicken centre;mutton shop;
fish market;rice traders;organic store;departmental store;ration shop;sabzi mandi;egg centre;dry fruits store;grocery mart;
big mart hypermarket;daily needs store;flour mill;provisions""",
    c.TRAVEL: """ola cabs;uber;uber india;rapido;irctc;indigo;air india;spicejet;akasa air;makemytrip;goibibo;cleartrip;redbus;
abhibus;yatra;ixigo;easemytrip;delhi metro dmrc;bmtc;best undertaking;ksrtc;tsrtc;apsrtc;msrtc;hyderabad metro;namma metro;
fastag;nhai toll;toll plaza;indian oil petrol pump;hp petrol pump;bharat petroleum;shell petrol;nayara energy fuel;
oyo rooms;blusmart;namma yatri;namma metro recharge;auto rickshaw fare;taxi service;tours and travels;filling station;
fuel station;service station petrol;parking;bus ticket;railway ticket;airlines;airport parking;car rental;zoomcar;
bike taxi;treebo hotels;travel agency;cng station;ev charging station""",
    c.BILLS: """jio recharge;jio postpaid;airtel;airtel postpaid;airtel broadband;vi recharge;vodafone idea;bsnl;act fibernet;
hathway broadband;tata play dth;dish tv;sun direct;bescom;msedcl;tata power;adani electricity;bses rajdhani;tsspdcl;apspdcl;
tneb;torrent power;hp gas;bharat gas;indane gas;indraprastha gas;mahanagar gas;delhi jal board;bwssb water;
hmwssb;electricity board;electricity bill;water bill;gas cylinder booking;mobile recharge;dth recharge;broadband internet;
property tax;municipal corporation;society maintenance;apartment maintenance;house rent;rent payment;pg hostel rent;
lic premium;hdfc life insurance;acko insurance;policybazaar;insurance premium;credit card bill payment;loan emi;
bajaj finance emi;postpaid bill;piped gas;waste collection charges""",
    c.SHOPPING: """amazon;amazon pay;flipkart;meesho;myntra;ajio;nykaa;tata cliq;snapdeal;croma;reliance digital;vijay sales;
lifestyle stores;shoppers stop;pantaloons;westside;zudio;max fashion;h and m;zara;decathlon;ikea;pepperfry;urban ladder;
lenskart;titan;tanishq;bata;nike;adidas;puma;fabindia;first cry;mamaearth;boat lifestyle;home centre;trends;
textiles;silks and sarees;garments;footwear;shoe mart;mobile store;electronics;furniture mart;jewellers;hardware store;
gift shop;fashion store;readymade dresses;optical store;steel and vessels;cosmetics shop;toy shop;tailors;
computer sales;watch showroom;leather bags""",
    c.HEALTH: """apollo pharmacy;medplus;tata 1mg;1mg;pharmeasy;netmeds;practo;dr lal pathlabs;srl diagnostics;thyrocare;metropolis lab;
fortis hospital;manipal hospital;max healthcare;apollo hospitals;aiims;narayana health;cult fit;cultfit;golds gym;anytime fitness;
medical store;sri sai medicals;pharmacy;chemist and druggist;dental clinic;eye hospital;diagnostic centre;nursing home;
childrens clinic;physiotherapy;gym;fitness studio;yoga classes;blood test lab;ayurvedic centre;homeo clinic;skin clinic;
multispeciality hospital;health checkup;vaccination centre;scan centre;wellness forever;health care clinic;generic medicines""",
    c.ENTERTAINMENT: """netflix;hotstar;disney hotstar;jiohotstar;amazon prime;prime video;sonyliv;zee5;spotify;gaana;youtube premium;
apple music;bookmyshow;pvr;inox;pvr inox;cinepolis;miraj cinemas;steam games;google play;playstation network;xbox;
wonderla;imagicaa;smaaash;timezone;audible;aha video;jiosaavn;paytm insider;cinemas;multiplex;movie tickets;
gaming zone;amusement park;water park;bowling alley;concert tickets;event tickets;theatre;fun city;snooker club;
music streaming;museum entry;zoo tickets;resort day outing;comedy show""",
    c.EDUCATION: """byjus;unacademy;vedantu;physics wallah;udemy;coursera;upgrad;simplilearn;great learning;scaler academy;
coding ninjas;whitehat jr;allen career institute;aakash institute;fiitjee;kumon;duolingo;nptel;ignou;kl university;
school fees;college fees;tuition fees;exam fee;public school;high school;coaching centre;university;engineering college;
hostel and tuition fee;book depot;stationery;books and stationery;library membership;study centre;computer training institute;
play school;kidzee;english classes;music classes;driving school;education society;academy;xerox and stationery;degree college""",
    c.INVESTMENTS: """groww;zerodha;zerodha broking;upstox;angel one;et money;kuvera;coin by zerodha;paytm money;indmoney;smallcase;
jar app;jar gold;digital gold;sip mutual fund;mutual fund;nps contribution;ppf deposit;sbi mutual fund;hdfc mutual fund;
icici prudential mutual fund;axis mutual fund;nippon india mf;parag parikh mutual fund;icici direct;hdfc securities;kotak securities;
motilal oswal;fixed deposit;recurring deposit;sukanya samriddhi;sovereign gold bond;stock broking;nsdl;cams;kfintech;
indian clearing corp;bse star mf;nse clearing;wealth management;sharekhan;dhan;5paisa capital;goldbees etf;
mirae asset mf;securities ltd;demat charges;sip instalment;elss fund""",
    c.TRANSFERS: """rahul sharma;priya reddy;amit kumar;sneha patel;venkatesh rao;anjali singh;mohammed imran;lakshmi devi;
suresh babu;divya nair;arjun mehta;pooja gupta;karthik iyer;fatima begum;ravi teja;sai krishna;nikhil joshi;kavya menon;
manish verma;swathi naidu;rohit yadav;deepika das;vijay kumar;sunita agarwal;abdul rahman;harish chandra;meena kumari;
gopal krishnan;neha kapoor;sandeep mishra;bhavana shetty;joseph mathew;ramesh;suresh;srinivas;aditya;ganesh patil;
rekha pillai;mahesh goud;self transfer;to own account;mr rajesh kumar;mrs anita;fund transfer;ajay singh rathore;tanvi kulkarni""",
}

CHALLENGE: dict[str, str] = {
    c.FOOD: """hyderabadi spice kitchen;burger singh;amma mess;chai sutta bar;the belgian waffle co;karachi bakery;pista house;
green park restaurant;sri krishna sweets;rolls mania;tibbs frankie;irani cafe;meghana foods;madras cafe""",
    c.GROCERIES: """vijetha supermarket;metro cash and carry;ganesh kirana and general;organic mandya;sri venkateswara provisions;
aavin milk;otipy vegetables;om sai super market;fresh fruits stall;village hypermarket;modern bazaar;gupta grocery""",
    c.TRAVEL: """vistara airlines;meru cabs;quick ride;chennai metro rail;essar petrol bunk;orange travels;confirmtkt;savaari car rentals;
kochi metro;bounce scooter rental;vrl travels;jio bp fuel;sri sai travels;gmr airport""",
    c.BILLS: """excitel broadband;cesc electricity;gujarat gas;tata sky recharge;pspcl;kseb;you broadband;star health insurance premium;
nobroker rent;mygate society dues;jio fiber;sbi card bill;bangalore water supply;home loan emi""",
    c.SHOPPING: """bewakoof;the souled store;kalyan jewellers;poorvika mobiles;chennai silks;levis;sangeetha mobiles;hopscotch;
raymond;royal footwear;damro furniture;wakefit;big c mobiles;purplle;sri lakshmi textiles""",
    c.HEALTH: """yashoda hospitals;care hospitals;truemeds;lucid diagnostics;frank ross pharmacy;clove dental;healthify me;
sri venkateswara medical hall;aster clinic;vijaya diagnostic;dr agarwals eye hospital;janaushadhi kendra;snap fitness;city nursing home""",
    c.ENTERTAINMENT: """asian cinemas;amb cinemas;mubi;sun nxt;hoichoi;epic games;snow world;carnival cinemas;crunchyroll;
district by zomato events;prasads imax;lionsgate play;adventure island park;wynk music""",
    c.EDUCATION: """testbook;doubtnut;edx;narayana junior college;sri chaitanya school;geeksforgeeks courses;pearson exam;vidya mandir school;
british council english;delhi public school;byte coding institute;gate academy;anna university;kids play school""",
    c.INVESTMENTS: """fyers securities;uti mutual fund;dsp mutual fund;kotak mutual fund sip;gullak gold;scripbox;wint wealth;
quant mutual fund;edelweiss broking;geojit financial;tata mutual fund;post office deposit;motilal index fund;safegold""",
    c.TRANSFERS: """naveen kumar;shreya ghoshal;padma priya;imtiaz ali;kiran kumar reddy;ashwini deshpande;george thomas;
varun malhotra;uma maheshwari;yash thakur;zoya khan;prakash raj;mr sunil shetty;bhanu prasad""",
}

_CITY = ["HYDERABAD", "BANGALORE", "MUMBAI", "DELHI", "CHENNAI", "PUNE", "VIJAYAWADA", "GUNTUR", "IN", "IND"]
_BANK = ["okaxis", "okhdfcbank", "ybl", "paytm", "ibl", "oksbi", "axl"]


def parse(raw: dict[str, str]) -> list[tuple[str, str]]:
    return [
        (name.strip(), category)
        for category, text in raw.items()
        for name in text.replace("\n", "").split(";")
        if name.strip()
    ]


def add_noise(name: str, rng: random.Random) -> str:
    """Make a clean merchant name look the way banks print it."""
    style = rng.randrange(8)
    if style == 0:
        name = name.upper()
    elif style == 1:
        name = f"{name} {rng.choice(_CITY)}".upper()
    elif style == 2:
        name = f"{name} {rng.choice(['pvt ltd', 'private limited', 'ltd', 'india'])}"
    elif style == 3:
        name = f"{name.replace(' ', '')}@{rng.choice(_BANK)}"
    elif style == 4:
        name = name.upper()[: rng.randint(9, 16)].strip()  # banks truncate long names
    elif style == 5:
        name = f"{rng.choice(['PAYTM', 'RAZORPAY', 'BILLDESK', 'PAYU', 'CCAVENUE'])}*{name.upper()}"
    elif style == 6:
        name = f"{name} {rng.randint(10, 9999)}"
    return name


def expand(pairs: list[tuple[str, str]], copies: int, seed: int) -> tuple[list[str], list[str]]:
    rng = random.Random(seed)
    texts, labels = [], []
    for name, category in pairs:
        for variant in {name, *(add_noise(name, rng) for _ in range(copies))}:
            texts.append(variant)
            labels.append(category)
    return texts, labels
