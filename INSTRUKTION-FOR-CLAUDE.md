Hjälp mig installera "Köksradion" på den här datorn. Svara på svenska och förklara i vardagliga ord, jag är inte utvecklare.

## Vad det är
En Bose SoundTouch-högtalare här hemma kan inte spela radio själv längre (Bose har stängt sin radiotjänst).
Programmet https://github.com/petterrastrom-star/bose-radio löser det: det körs i bakgrunden på den här datorn,
märker när någon trycker på knapp 1–6 på högtalaren och skickar då rätt Sveriges Radio-kanal till högtalaren
via AirPlay. Datorns eget ljud används inte och får inte påverkas.

## Gör så här
1. Ta reda på om datorn är Mac eller Windows.
2. Kolla att Python 3.9 eller nyare finns. Saknas det: be mig installera det från https://www.python.org/downloads/
   (på Windows: kryssa i "Add python.exe to PATH"). Installera inget annat än Python och det programmet självt behöver.
3. Hämta programmet till en egen mapp:
   - Mac: `~/Koksradion` (git clone, eller ladda ner https://github.com/petterrastrom-star/bose-radio/archive/refs/heads/main.zip och packa upp)
   - Windows: `C:\Koksradion`
4. Installera:
   - Mac: kör `bash installera-mac.command` i mappen.
   - Windows: kör `1-installera.bat` **som administratör** (be mig högerklicka och välja "Kör som administratör"
     om du inte kan göra det själv).
5. Om datorn frågar om Python får hitta enheter på lokalt nätverk, eller ta emot inkommande anslutningar: be mig klicka **Tillåt**.
6. Kontrollera i loggfilen `bose-radio.log` i mappen att det står "Hittade högtalaren" / "Valde automatiskt Bose-högtalaren"
   och "Lyssnar på högtalarens knappar". Programmet hittar högtalaren och läser av vilka kanaler som redan ligger
   på knapparna av sig självt. Finns flera Bose-högtalare: öppna http://localhost:8742, tryck "Sök" och låt mig välja.
7. Be mig trycka på knapp 1 på högtalaren. Efter ca 4 sekunder ska radio höras. Kolla loggen om inte.
8. Visa mig inställningssidan http://localhost:8742 och fråga om knapparna har rätt kanaler
   (särskilt vilken lokal P4-kanal vi vill ha). Ändra där, inte i filerna.

## Viktigt
- **Datorn får inte somna**, annars slutar knapparna fungera. Hjälp mig ställa in det:
  - Mac: Systeminställningar → Batteri/Energi → "Förhindra automatisk vila när skärmen är avstängd" (vid nätadapter).
    En bärbar Mac med stängt lock fungerar inte.
  - Windows: Inställningar → System → Ström → "Försätt enheten i viloläge" = Aldrig (när den är ansluten).
- Ändra inte datorns ljudinställningar, standardhögtalare eller något annat som inte rör det här programmet.
- Om något krånglar: kör `2-testa-synligt.bat` (Windows) eller `.venv/bin/python bose_radio.py` i mappen (Mac)
  för att se felet, och läs `README.md` i mappen.
- Avinstallera: `3-avinstallera.bat` (Windows, som administratör) eller `bash avinstallera-mac.command` (Mac).
