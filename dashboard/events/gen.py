# erzeugt lichtvorhang_events.yaml
import json,yaml
# id,name,symbol,art,von,bis (MM-DD | o<Tage ab Ostern> | m = Muttertag | eigen), Einstellungen, an
S=lambda b,g="",i=0,w=30,v="15:00",e="23:00":f"{i}|{v}|{e}|{w}|{b.replace(' ',',')}|{g}||"
E=[
("silvester","Silvester","mdi:firework","ablauf","12-31","12-31",S("0270",i=1,v="23:00",e="01:30"),1),
("neujahr","Neujahr","mdi:glass-flute","bilder","01-01","01-01",S("0297 0293","FROHES NEUES JAHR"),1),
("geburtstag","Geburtstag","mdi:cake-variant","bilder","eigen","eigen",S("5038 0123 5057","ALLES GUTE"),1),
("eigen1","Eigenes Event 1","mdi:star","bilder","eigen","eigen",S("5057 0293"),1),
("eigen2","Eigenes Event 2","mdi:star-outline","bilder","eigen","eigen",S("5057 0293"),1),
("valentin","Valentinstag","mdi:heart","bilder","02-14","02-14",S("0063 0106 0138 0176 0211","ICH LIEBE DICH"),1),
("karneval","Karneval","mdi:drama-masks","bilder","o-52","o-47",S("0040 0045 0282 5057","HELAU ALAAF"),1),
("stpatrick","St. Patrick’s Day","mdi:clover","bilder","03-17","03-17",S("0124 0266 0342 0167 0218"),1),
("ostern","Ostern","mdi:egg-easter","bilder","o-2","o1",S("0191 0203 0239 0244 0273 0084","FROHE OSTERN"),1),
("vatertag","Vatertag","mdi:human-male-child","bilder","o39","o39",S("0090 0198 0307 0308 0323 0381","DANKE PAPA"),1),
("muttertag","Muttertag","mdi:flower","bilder","m","m",S("0085 0230 0296 0341","DANKE MAMA"),1),
("kindertag","Kindertag","mdi:teddy-bear","bilder","06-01","06-01",S("5043"),1),
("halloween","Halloween","mdi:pumpkin","bilder","10-31","10-31",S("0001 0009 0026 0177 0188 0208 0390","SUESS ODER SAURES"),1),
("nikolaus","Nikolaus","mdi:shoe-formal","bilder","12-06","12-06",S("0235 0121 0411","HOHOHO"),1),
("weihnachten","Weihnachten","mdi:pine-tree","bilder","12-24","12-26",S("0219 0130 0136 0151 0066","FROHES FEST"),1),
("advent","Advent","mdi:candle","bilder","12-01","12-23",S("0066 0049 0159 0284"),0),
("fruehling","Frühling","mdi:flower-tulip","bilder","03-20","05-31",S("5008 5086 0330 5011",w=60),0),
("sommer","Sommer","mdi:white-balance-sunny","bilder","06-01","08-31",S("5010 5006 5096 5017",w=60),0),
("herbst","Herbst","mdi:leaf","bilder","09-22","11-20",S("0227 0164 5018",w=60),0),
("winter","Winter","mdi:snowflake","bilder","12-27","02-28",S("0006 0073 0101 0120 0181 0245",w=60),0)]
keys=("id","name","icon","art","s","e","std")
DEF=json.dumps([dict(zip(keys,x[:7])) for x in E],ensure_ascii=False)
LISTE="""{% set defs = """+DEF+""" %}
{% set tag = (now() - timedelta(hours=5)).date() %}
{% set hier = now() - timedelta(hours=5) %}
{% set min = hier.hour*60 + hier.minute %}
{% set plan = is_state('schedule.govee_vorhang_zeitplan','on') and is_state('automation.goovee_lichtvorhang','on') %}
{% set ns = namespace(l=[]) %}
{% for d in defs %}
{% set roh = states('input_text.lichtvorhang_ev_' ~ d.id) %}
{% set w = (roh if roh.split('|')|length == 8 else d.std).split('|') %}
{% set mehr = [2,3,4]|map('string')|map('regex_replace','^','input_text.lichtvorhang_ev_' ~ d.id ~ '_')|map('states')|join(',') if roh.split('|')|length == 8 else '' %}
{% set an = is_state('input_boolean.lichtvorhang_ev_' ~ d.id,'on') %}
{% set immer = w[0] == '1' %}
{% set r = namespace(a=none, b=none) %}
{% for y in [tag.year-1, tag.year, tag.year+1] %}
{% if r.b is none or r.b < tag %}
{% if d.s[0] == 'o' %}
{% set a=y%19 %}{% set b=y//100 %}{% set c=y%100 %}{% set h=(19*a+b-b//4-(b-(b+8)//25+1)//3+15)%30 %}{% set l=(32+2*(b%4)+2*(c//4)-h-c%4)%7 %}{% set m=(a+11*h+22*l)//451 %}{% set t=h+l-7*m+114 %}
{% set o = strptime('%d-%02d-%02d' % (y,t//31,t%31+1),'%Y-%m-%d').date() %}
{% set r.a = o + timedelta(days=d.s[1:]|int) %}{% set r.b = o + timedelta(days=d.e[1:]|int) %}
{% elif d.s == 'm' %}
{% set o = strptime('%d-05-01' % y,'%Y-%m-%d').date() %}
{% set r.a = o + timedelta(days=(6-o.weekday())%7+7) %}{% set r.b = r.a %}
{% else %}
{% set p = (w[6].split(' ') if d.s == 'eigen' else [d.s,d.e]) %}
{% set a = strptime(y ~ '-' ~ p[0],'%Y-%m-%d',none) %}{% set b = strptime(y ~ '-' ~ p[-1],'%Y-%m-%d',none) %}
{% if a is not none and b is not none %}
{% set r.a = a.date() %}{% set r.b = b.date() %}
{% if r.b < r.a %}{% set r.b = strptime((y+1) ~ '-' ~ p[-1],'%Y-%m-%d',b).date() %}{% endif %}
{% endif %}
{% endif %}
{% endif %}
{% endfor %}
{% set v = (w[1][:2]|int(15)*60 + w[1][3:]|int(0) - 300) % 1440 %}{% set z = (w[2][:2]|int(23)*60 + w[2][3:]|int(0) - 300) % 1440 %}
{% if d.art == 'ablauf' %}{% set v = 1078 %}{% set z = 1230 %}{% endif %}
{% set heute = r.a is not none and r.a <= tag <= r.b %}
{% set zeit = (v <= min < z) if (immer or d.art == 'ablauf') else true %}
{% set ns.l = ns.l + [dict(id=d.id, name=(w[7] or d.name), icon=d.icon, art=d.art, eigen=(d.s=='eigen'), an=an, immer=immer, von=w[1], bis=w[2], wechsel=w[3]|int(30), bilder=(w[4] ~ ',' ~ mehr).split(',')|select('match','^([0-9]{4,6}|[ea][0-9a-f]{12}|f[0-9a-f]{6}|s[^,|]{1,40})$')|reject('match','^a' if d.art == 'ablauf' else '^$')|list, gruss=w[5], beginn=(r.a|string if r.a is not none else ''), ende=(r.b|string if r.b is not none else ''), tag=tag|string, jetzt=(an and heute and zeit and (immer or plan)))] %}
{% endfor %}
{{ ns.l }}"""
A="(state_attr('sensor.lichtvorhang_events','liste') or []) | selectattr('jetzt') | list | first | default({'id':'','art':''})"
FREI="{{ is_state('input_boolean.lichtvorhang_zeitplan_pause','off') and is_state('input_boolean.lichtvorhang_ablauf_laeuft','off') }}"
PLANAN="is_state('schedule.govee_vorhang_zeitplan','on')"
IMMER="((state_attr('sensor.lichtvorhang_events','liste') or []) | selectattr('jetzt') | selectattr('immer') | list | length > 0)"
# Inhalte: 0270 = Design, e<id> = eigenes Bild, a<id> = Ablauf, s<Name> = große Szene, f<rrggbb> = Farbe
SOLL="('design:' ~ c.i if c.i[0] in '0123456789' else 'entwurf:' ~ c.i[1:] if c.i[0] == 'e' else c.i[1:])"
MERK={"action":"input_text.set_value","target":{"entity_id":"input_text.lichtvorhang_event_lauf"},"data":{"value":"{{ a.id ~ '|' ~ a.tag ~ '|' ~ c.i ~ '|' ~ (now().timestamp()|int) ~ '|' ~ ('1' if a.immer else '0') }}"}}
# Ein Ablauf endet spätestens beim nächsten Wechsel oder am Ende des Events
BIS="""{% set ziel = today_at(a.bis) %}{% if a.immer %}{% set ende = as_timestamp(ziel if ziel > now() else ziel + timedelta(days=1)) %}{% else %}{% set ende = as_timestamp(state_attr('schedule.govee_vorhang_zeitplan','next_event'), now().timestamp() + 43200) %}{% endif %}{{ dict(ablauf=c.i[1:], bis=([ende, now().timestamp() + a.wechsel*60 - 25]|min|int if a.wechsel > 0 and a.bilder|length > 1 else ende|int)) }}"""
def zeige(start):return [
 {"variables":{"start":start}},
 # Fehlt ein Inhalt inzwischen, kommt der nächste dran
 {"repeat":{"sequence":[
   {"variables":{"c":"{{ dict(i=a.bilder[(start|int + repeat.index - 1) % a.bilder|length]) }}"}},
   {"choose":[
     {"conditions":"{{ c.i[0] == 'a' }}","sequence":[MERK,{"action":"kiraportal.ablauf_starten","data":BIS,"continue_on_error":True}]},
     {"conditions":"{{ c.i[0] == 'f' }}","sequence":[{"action":"script.lichtvorhang_farbe","data":{"rgb_color":"{{ [c.i[1:3]|int(0,16), c.i[3:5]|int(0,16), c.i[5:7]|int(0,16)] }}"},"continue_on_error":True},MERK]},
     {"conditions":"{{ c.i[0] == 'e' }}","sequence":[{"action":"script.lichtvorhang_entwurf","data":{"entwurf":"{{ c.i[1:] ~ '' }}"},"continue_on_error":True}]},
     {"conditions":"{{ c.i[0] == 's' }}","sequence":[{"action":"script.lichtvorhang_gross","data":{"szene":"{{ c.i[1:] }}"},"continue_on_error":True}]}],
    "default":[{"action":"script.lichtvorhang_design","data":{"nr":"{{ c.i }}"},"continue_on_error":True}]},
   {"if":"{{ c.i[0] not in 'af' and is_state('input_text.lichtvorhang_grosse_szene', "+SOLL+") }}","then":[MERK]}],
  "until":"{{ states('input_text.lichtvorhang_event_lauf').split('|')[2:3] == [a.bilder[(start|int + repeat.index - 1) % a.bilder|length] ~ ''] or repeat.index >= [3, a.bilder|length]|min }}"}}]
# (c.i statt einer Zahl: HA macht sonst aus 5038 eine Zahl)
# Hat seit dem letzten Bild jemand etwas anderes gewählt oder ausgeschaltet?
RUHE="""{% set i = m[2] ~ '' %}{{ is_state('light.lichtvorhang','on') and i != 'fremd' and (i[0] in 'af' or is_state('input_text.lichtvorhang_grosse_szene', """+SOLL.replace("c.i","i")+""")) and (['farbe','szene','paar'] + ([] if i[0] == 'a' else ['design','entwurf','gross'])) | map('regex_replace','^','script.lichtvorhang_') | map('state_attr','last_triggered') | reject('none') | map('as_timestamp') | select('gt', m[3]|int + 2) | list | length == 0 }}"""
WEITER="{{ a.bilder|length > 1 and a.wechsel > 0 and now().timestamp() - m[3]|int >= a.wechsel*60 - 20 }}"
NAECHSTES="{{ (a.bilder.index(m[2] ~ '') + 1) % a.bilder|length if (m[2] ~ '') in a.bilder else 0 }}"
AN={"action":"script.lichtvorhang_sicher_an"}
AUS={"if":"{{ not ("+PLANAN+" and is_state('automation.goovee_lichtvorhang','on')) }}","then":[{"action":"light.turn_off","target":{"entity_id":"light.lichtvorhang"}}]}
LEER={"action":"input_text.set_value","target":{"entity_id":"input_text.lichtvorhang_event_lauf"},"data":{"value":"-"}}
P={
"input_boolean":{**{f"lichtvorhang_ev_{x[0]}":{"name":f"Lichtvorhang Event {x[1]}","icon":x[2]} for x in E},
  "lichtvorhang_zeitplan_pause":{"name":"Lichtvorhang Zeitplan pausiert","icon":"mdi:clock-remove-outline"},
  "lichtvorhang_ablauf_laeuft":{"name":"Lichtvorhang Ablauf läuft","icon":"mdi:playlist-play"}},
"input_text":{**{f"lichtvorhang_ev_{x[0]}":{"name":f"Lichtvorhang Event {x[1]} Einstellungen","max":255} for x in E},
  # Fortsetzung der Inhalte, wenn das Hauptfeld voll ist
  **{f"lichtvorhang_ev_{x[0]}_{n}":{"name":f"Lichtvorhang Event {x[1]} Inhalte {n}","max":255} for x in E for n in (2,3,4)},
  "lichtvorhang_event_lauf":{"name":"Lichtvorhang laufendes Event","max":100}},
"shell_command":{"lichtvorhang_gruss":"python3 /config/govee/gruss.py {{ worte | string | upper | regex_replace('[^A-Z0-9 ]','') }}"},
"script":{"lichtvorhang_sicher_an":{"alias":"Lichtvorhang sicher einschalten","icon":"mdi:power","mode":"queued","description":"Schaltet beide Vorhänge ein und prüft, ob sie wirklich an sind, bis zu 5 Versuche. Endet sonst mit einem Fehler.",
  "sequence":[
   {"repeat":{"sequence":[{"action":"light.turn_on","target":{"entity_id":"light.lichtvorhang"},"continue_on_error":True},{"delay":3},{"wait_template":"{{ is_state('light.lichtvorhang','on') }}","timeout":12,"continue_on_timeout":True}],
     "until":"{{ is_state('light.lichtvorhang','on') or repeat.index >= 5 }}"}},
   {"if":"{{ not is_state('light.lichtvorhang','on') }}","then":[
     {"action":"persistent_notification.create","data":{"notification_id":"lichtvorhang_an","title":"Lichtvorhang","message":"Der Lichtvorhang ließ sich um {{ now().strftime('%H:%M') }} Uhr nicht einschalten."}},
     {"stop":"Der Lichtvorhang ist nicht an","error":True}],
    "else":[{"action":"persistent_notification.dismiss","data":{"notification_id":"lichtvorhang_an"}}]}]}},
"template":[{"triggers":[{"trigger":"time_pattern","minutes":"/1"},{"trigger":"homeassistant","event":"start"},{"trigger":"event","event_type":"event_template_reloaded"},
   {"trigger":"state","entity_id":[f"input_{k}.lichtvorhang_ev_{x[0]}" for x in E for k in("boolean","text")]+[f"input_text.lichtvorhang_ev_{x[0]}_{n}" for x in E for n in (2,3,4)]+["schedule.govee_vorhang_zeitplan","automation.goovee_lichtvorhang"]}],
  "sensor":[{"name":"Lichtvorhang Events","unique_id":"lichtvorhang_events","icon":"mdi:calendar-star","state":"bereit","attributes":{"liste":LISTE}}]}],
"automation":[
 {"id":"lichtvorhang_events","alias":"Lichtvorhang Events","description":"Zeigt an Festtagen passende Bilder. Prüft vor jedem Start, ob der Vorhang an ist. Einstellungen: Lichtvorhang, Unterseite Events.","mode":"single","max_exceeded":"silent",
  "triggers":[{"trigger":"time_pattern","seconds":"5"}],
  "conditions":[],
  "actions":[
   {"variables":{"a":"{{ "+A+" }}","m":"{{ states('input_text.lichtvorhang_event_lauf').split('|') }}","vor":"{{ a.art == 'ablauf' and '23:01' <= now().strftime('%H:%M') <= '23:44' }}"}},
   {"choose":[
    # Ein Ablauf läuft: nur eingreifen, wenn er zu einem Event gehört, das vorbei ist
    {"conditions":"{{ not ("+FREI.strip("{} ")+") }}","sequence":[{"if":"{{ m|length == 5 and (m[2] ~ '')[0] == 'a' and a.id != m[0] }}","then":[{"action":"kiraportal.ablauf_stoppen","continue_on_error":True}]}]},
    # Silvester: eigene Inhalte nur von 23:01 bis 23:44 Uhr, davor und danach gehört der Vorhang dem Countdown
    {"conditions":"{{ a.art == 'ablauf' and not vor }}","sequence":[{"if":"{{ m|length == 5 }}","then":[LEER]}]},
    # Das Startbild 0270 hat das Silvester-Programm um 23:00 Uhr schon gezeigt
    {"conditions":"{{ vor and a.bilder|length > 0 and m[0] != a.id and a.bilder[0] ~ '' == '0270' and is_state('input_text.lichtvorhang_grosse_szene','design:0270') }}","sequence":[{**MERK,"data":{"value":MERK["data"]["value"].replace("~ c.i ~","~ '0270' ~")}}]},
    {"conditions":"{{ a.id != '' and a.bilder|length > 0 and (m|length != 5 or m[0] != a.id or m[1] != a.tag) }}","sequence":[AN,
      {"if":"{{ a.gruss|trim != '' and not vor }}","then":[{"action":"shell_command.lichtvorhang_gruss","data":{"worte":"{{ a.gruss }}"},"continue_on_error":True},{"delay":2}]},
      *zeige("0")]},
    # Nächster Inhalt, aber nur wenn niemand den Vorhang ausgeschaltet oder etwas anderes gewählt hat
    {"conditions":["{{ a.id != '' and m|length == 5 and m[0] == a.id }}",WEITER,RUHE],"sequence":zeige(NAECHSTES)},
    {"conditions":"{{ a.id == '' and m|length == 5 }}","sequence":[LEER,{"if":"{{ m[4] == '1' }}","then":[AUS]}]}]}]},
 {"id":"lichtvorhang_event_fremd","alias":"Lichtvorhang Event abgelöst","description":"Hat jemand einen Ablauf des Events beendet oder etwas anderes gewählt, ändert das Event an diesem Tag nichts mehr.","mode":"single",
  "triggers":[{"trigger":"event","event_type":"kiraportal_ablauf_beendet","event_data":{"grund":"fremd"}}],
  "conditions":["{{ (states('input_text.lichtvorhang_event_lauf').split('|')[2:3] or ['-'])[0] == 'a' ~ trigger.event.data.ablauf }}"],
  "actions":[{"action":"input_text.set_value","target":{"entity_id":"input_text.lichtvorhang_event_lauf"},"data":{"value":"{% set m = states('input_text.lichtvorhang_event_lauf').split('|') %}{{ ([m[0], m[1], 'fremd'] + m[3:])|join('|') }}"}}]},
 {"id":"lichtvorhang_pause_ende","alias":"Lichtvorhang nach Ablauf","description":"Nach einem Ablauf, der den Zeitplan ignoriert hat, gilt wieder der Zeitplan.","mode":"single",
  "triggers":[{"trigger":"state","entity_id":"input_boolean.lichtvorhang_zeitplan_pause","from":"on","to":"off"}],
  "conditions":["{{ not "+IMMER+" and is_state('automation.goovee_lichtvorhang','on') }}"],"actions":[AUS]}]}
class D(yaml.SafeDumper):pass
D.ignore_aliases=lambda s,d:True
D.add_representer(str,lambda d,s:d.represent_scalar("tag:yaml.org,2002:str",s,style="|" if "\n" in s else None))
open("lichtvorhang_events.yaml","w").write("# Events am Lichtvorhang. Einstellungen je Event: ignorieren|von|bis|Wechsel Minuten|Inhalte|Gruß|MM-TT MM-TT|Name\n# Inhalte: 0270 = Design, e<id> = eigenes Bild, a<id> = Ablauf, s<Name> = große Szene, f<rrggbb> = Farbe\n"+yaml.dump(P,Dumper=D,allow_unicode=True,sort_keys=False,width=100000))
json.dump({x[0]:[x[6],x[7]] for x in E},open("std.json","w"),ensure_ascii=False)
# Zeitplan-Automation (HA-Oberfläche)
json.dump({"alias":"Goovee Lichtvorhang","description":"Zeitplan. Schaltet nicht aus, solange ein Event oder Ablauf den Zeitplan ignorieren darf.","mode":"queued","triggers":[{"trigger":"state","entity_id":["schedule.govee_vorhang_zeitplan"],"to":["on","off"]}],"conditions":[],"actions":[{"choose":[
 {"conditions":[{"condition":"state","entity_id":"schedule.govee_vorhang_zeitplan","state":["on"]}],"sequence":[{"action":"script.lichtvorhang_sicher_an"}]},
 {"conditions":[{"condition":"state","entity_id":"schedule.govee_vorhang_zeitplan","state":["off"]},{"condition":"template","value_template":"{{ is_state('input_boolean.lichtvorhang_zeitplan_pause','off') and not "+IMMER+" }}"}],"sequence":[{"action":"light.turn_off","metadata":{},"target":{"entity_id":"light.lichtvorhang"},"data":{}}]}]}]},open("zeitplan.json","w"),ensure_ascii=False)
