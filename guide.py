"""Step-by-step build guides, adapted to the chosen parts. No AI."""


def build_guide(build, results, lang):
    """Steps for a whole PC, in the order that needs the least rework."""
    en = lang == "en"
    keys = {r[1]: r[2] for r in results}
    cooler, board, gpu = build["CPUCooler"]["name"], build["Motherboard"]["name"], build["GPU"]
    sticks = sum(k["modules"]["quantity"] for k in build["RAM"])
    ddr5 = build["Motherboard"]["memory"]["ram_type"] == "DDR5"
    steps = []

    def add(english, danish):
        steps.append(english if en else danish)

    add("**Prepare.** Clear a table, find a Phillips screwdriver and keep the manuals for the motherboard and case open. Touch bare metal now and then to remove static electricity.",
        "**Forbered.** Ryd et bord, find en stjerneskruetrækker, og hav manualerne til bundkort og kabinet fremme. Rør ved blankt metal en gang imellem for at fjerne statisk elektricitet.")
    checks = [r for r in results if r[0] in ("warn", "unknown")]
    if checks:
        add("**Settle the open points first.** Go through every \"Note\" and \"Check this\" in the compatibility list before you open any packaging, so you can still return parts.",
            "**Afklar de åbne punkter først.** Gennemgå alle \"Bemærk\" og \"Tjek dette\" i kompatibilitetslisten, før du åbner emballagen, så du stadig kan returnere delene.")
    add(f"**Fit the CPU.** Put the {board} on its box. Lift the socket lever, line up the triangle on the {build['CPU']['name']} with the one on the socket, lower it in without pressing, and close the lever.",
        f"**Montér processoren.** Læg {board} oven på æsken. Løft armen ved soklen, ret trekanten på {build['CPU']['name']} ind efter trekanten på soklen, læg den i uden at trykke, og luk armen.")
    add("**Fit the SSD.** Remove the M.2 cover nearest the CPU, slide the drive in at an angle, press it down and fasten it. Peel the film off the cover's thermal pad.",
        "**Montér SSD'en.** Fjern M.2-dækslet nærmest processoren, skub drevet skråt ind, tryk det ned, og gør det fast. Fjern folien fra dækslets termiske pude.")
    if sticks == 2:
        add("**Fit the RAM.** With four slots, use the second and fourth from the CPU. With two slots, use both. Press until the clips snap shut.",
            "**Montér RAM.** Ved fire pladser bruges nummer to og fire fra processoren. Ved to pladser bruges begge. Tryk, til klemmerne klikker.")
    else:
        add("**Fit the RAM.** Follow the slot order in the motherboard manual. Press until the clips snap shut.",
            "**Montér RAM.** Følg rækkefølgen i bundkortets manual. Tryk, til klemmerne klikker.")
    add("**Prepare the case.** Remove both side panels, fit the I/O shield if it is loose, and check that the standoffs match the motherboard's holes.",
        "**Gør kabinettet klar.** Fjern begge sidepaneler, montér I/O-pladen hvis den er løs, og tjek at afstandsstykkerne passer til bundkortets huller.")
    add(f"**Fit the power supply.** Slide in the {build['PSU']['name']} with the fan towards the vent. Attach any loose cables you need first. Never use cables from another power supply.",
        f"**Montér strømforsyningen.** Skub {build['PSU']['name']} ind med blæseren mod ventilationshullerne. Sæt først de løse kabler i, som du skal bruge. Brug aldrig kabler fra en anden strømforsyning.")
    add("**Fit the motherboard.** Lead the CPU power cable to the top left corner first. Lower the board onto the standoffs and fasten the screws loosely, then tighten them.",
        "**Montér bundkortet.** Før først CPU-strømkablet op til øverste venstre hjørne. Læg bundkortet på afstandsstykkerne, sæt skruerne løst i, og spænd dem til sidst.")
    raised = keys.get("ram_height_raise")
    add(f"**Fit the cooler.** Mount the bracket for {build['CPU']['socket']}, remove the film under the {cooler}, put a pea-sized drop of thermal paste on the CPU, and tighten the screws a little at a time, alternating. Connect the fan to CPU_FAN."
        + (f" Move the front fan up {raised['raise']:g} mm so it clears the RAM." if raised else ""),
        f"**Montér køleren.** Sæt beslaget til {build['CPU']['socket']} på, fjern folien under {cooler}, kom en ærtestor klat kølepasta på processoren, og spænd skruerne lidt ad gangen på skift. Sæt blæseren i CPU_FAN."
        + (f" Flyt den forreste blæser {raised['raise']:g} mm op, så der er plads til RAM." if raised else ""))
    add("**Connect the cables.** 24-pin to the motherboard, 8-pin to the CPU, front-panel USB and audio, case fans, and the power button. The manual shows where the small power-button pins go.",
        "**Forbind kablerne.** 24-pin til bundkortet, 8-pin til processoren, USB og lyd til fronten, kabinetblæsere og tænd/sluk-knappen. Manualen viser, hvor de små stik til knappen skal sidde.")
    if gpu:
        need = gpu.get("power_connectors") or {}
        if need.get("pcie_12V_2x6") or need.get("pcie_12VHPWR"):
            plug = ("the 12V cable. Push it fully in and do not bend it close to the plug",
                    "12V-kablet. Tryk det helt i bund, og bøj det ikke tæt på stikket")
        elif (need.get("pcie_8_pin") or 0) > 1:
            plug = (f"{need['pcie_8_pin']} PCIe cables, preferably separate ones", f"{need['pcie_8_pin']} PCIe-kabler, helst separate")
        else:
            plug = ("the PCIe power cable", "PCIe-strømkablet")
        add(f"**Fit the graphics card last.** Remove the slot covers, press the {gpu['name']} into the top long slot until it clicks, screw it in, and connect {plug[0]}.",
            f"**Montér grafikkortet til sidst.** Fjern dækpladerne, tryk {gpu['name']} ned i den øverste lange plads, til det klikker, skru det fast, og forbind {plug[1]}.")
    screen = ("graphics card", "grafikkortet") if gpu else ("motherboard", "bundkortet")
    add(f"**Test before closing.** Connect the screen to the {screen[0]}, plus a keyboard and power, and turn it on. Open the BIOS with Delete or F2 and check that the CPU, RAM and SSD are listed."
        + (" The first start with DDR5 can take several minutes with a black screen." if ddr5 else ""),
        f"**Test før du lukker.** Forbind skærmen til {screen[1]} samt tastatur og strøm, og tænd. Åbn BIOS med Delete eller F2, og tjek at processor, RAM og SSD vises."
        + (" Første start med DDR5 kan tage flere minutter med sort skærm." if ddr5 else ""))
    profile = "EXPO" if ddr5 else "XMP/DOCP"
    add(f"**Turn on {profile}** in the BIOS so the RAM runs at its rated speed. If the PC becomes unstable, choose a lower speed.",
        f"**Slå {profile} til** i BIOS, så RAM kører med den angivne hastighed. Bliver pc'en ustabil, så vælg en lavere hastighed.")
    add("**Install Windows** from a USB stick made with Microsoft's Media Creation Tool, run Windows Update, and install the graphics driver from the manufacturer's site. Then close the case.",
        "**Installér Windows** fra et USB-stik lavet med Microsofts Media Creation Tool, kør Windows Update, og hent grafikdriveren hos producenten. Luk derefter kabinettet.")
    return steps


def upgrade_guide(up, lang):
    """Steps for the parts that change, and nothing else."""
    en = lang == "en"
    how, keys = up["how"], {r[1]: r[2] for r in up["results"]}
    new = {p["category"]: p["name"] for p in up["buy"]}
    steps = []

    def add(english, danish):
        steps.append(english if en else danish)

    add("**Back up** anything you cannot lose.", "**Tag backup** af alt, du ikke kan undvære.")
    clone = "windows_drive" in keys
    if clone:
        add("**Plan the Windows move.** Either clone the old drive to the new one, using a USB adapter for M.2 drives, or make a Windows USB stick and install from scratch.",
            "**Planlæg flytningen af Windows.** Klon enten det gamle drev til det nye med en USB-adapter til M.2-drev, eller lav et Windows-USB-stik og installér forfra.")
    if how["CPU"]:
        add("**Update the BIOS first**, while the old CPU is still fitted, if the motherboard's CPU list says the new CPU needs it. If the drive is encrypted, save the BitLocker recovery key.",
            "**Opdatér BIOS først**, mens den gamle processor stadig sidder i, hvis bundkortets CPU-liste siger, at den nye kræver det. Er drevet krypteret, så gem BitLocker-gendannelsesnøglen.")
    add("**Turn off and unplug the PC.** Hold the power button for five seconds, open the side panel and touch bare metal.",
        "**Sluk pc'en, og træk stikket ud.** Hold tænd-knappen inde i fem sekunder, åbn sidepanelet, og rør ved blankt metal.")
    if how["GPU"]:
        add(f"**Swap the graphics card.** Unplug its power, remove the screws, press the slot's release tab and lift it out. Fit the {new['GPU']} and connect its power.",
            f"**Skift grafikkortet.** Tag strømmen fra, fjern skruerne, tryk på låsen ved pladsen, og løft kortet ud. Montér {new['GPU']}, og forbind strømmen.")
    if how["CPU"]:
        add(f"**Swap the CPU.** Run the PC for a few minutes first so the paste is warm, then twist the cooler gently off. Clean off the old paste, fit the {new['CPU']}, add new paste and refit the cooler.",
            f"**Skift processoren.** Lad først pc'en køre et par minutter, så pastaen er varm, og vrid derefter køleren forsigtigt af. Tør den gamle pasta af, montér {new['CPU']}, kom ny pasta på, og sæt køleren på igen.")
    if how["RAM"]:
        raised = keys.get("ram_height_raise")
        lift = (f" Move the cooler's front fan up {raised['raise']:g} mm.", f" Flyt kølerens forreste blæser {raised['raise']:g} mm op.") if raised else ("", "")
        if how["RAM"] == "add":
            add(f"**Add the RAM.** Put the {new['RAM']} in the two free slots, so each kit has its own pair. You may need to take off the cooler's front fan to reach.{lift[0]}",
                f"**Tilføj RAM.** Sæt {new['RAM']} i de to ledige pladser, så hvert sæt har sit eget par. Du skal måske tage kølerens forreste blæser af for at komme til.{lift[1]}")
        else:
            add(f"**Swap the RAM.** Take out the old sticks and put the {new['RAM']} in the same slots.{lift[0]}",
                f"**Skift RAM.** Tag de gamle moduler ud, og sæt {new['RAM']} i de samme pladser.{lift[1]}")
    if how["Storage"]:
        verb = ("Remove the smallest drive and fit", "Fjern det mindste drev, og montér") if how["Storage"] == "replace" else ("Fit", "Montér")
        add(f"**Fit the SSD.** {verb[0]} the {new['Storage']} in the M.2 slot. The graphics card may have to come out first.",
            f"**Montér SSD'en.** {verb[1]} {new['Storage']} i M.2-pladsen. Grafikkortet skal måske ud først.")
    add("**Start the PC with the case open** and check in the BIOS that the new parts are listed.",
        "**Start pc'en med åbent kabinet**, og tjek i BIOS, at de nye dele vises.")
    if how["RAM"] or how["CPU"]:
        add("**Turn on XMP, DOCP or EXPO** in the BIOS. If the PC is unstable, lower the RAM speed one step at a time.",
            "**Slå XMP, DOCP eller EXPO til** i BIOS. Er pc'en ustabil, så sænk RAM-hastigheden et trin ad gangen.")
    if clone:
        add("**Start Windows from the new drive** and check your files before you erase the old one.",
            "**Start Windows fra det nye drev**, og tjek dine filer, før du sletter det gamle.")
    if how["Storage"] == "add":
        add("**Format the new drive** in Windows Disk Management.", "**Formatér det nye drev** i Diskhåndtering i Windows.")
    return steps
