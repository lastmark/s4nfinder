# admin finder

subdomain + path hunter for admin panels. pure stdlib python, no pip shit.
(subdomain + path dozarawa bo dozinaway admin panel. stdlib pip w bazmw razmi nawe
## run
    git clone https://github.com/lastmark/s4nfinder
    cd s4nfinder
    python3 adminfinder.py (run krdn ba auto ashtwani larey cli run kay)

walks you through it. or straight from the cli:

    python3 adminfinder.py -t target.tld -m sub
    python3 adminfinder.py -t https://target.tld -m path -T 30
    python3 adminfinder.py -t target.tld -m both --passive --report out.md --shot

## flags

    -m sub|path|both      what to hunt(atawe chy bdozitawa)
    -w file|dir           custom wordlist, overrides wordlists/(wordlisteki custom ashtwani away xoi bakar beni dli xot)
    -T 20                 threads
    -s 200,401,403        status codes worth printing(aw status code'anay atawe la terminalakaw bnusre, 200 bo Success 401 bo Rega penadraw, 403 haman shta xow searchy boka)
    -f                    follow redirects(dwa kawtni redirect)
    -b "session=..."      cookie for authenticated runs(ashtwani cookie zyakai bo run krdni repedraw)
    -x http://127.0.0.1:8080   burp proxy
    -o out.json|csv|txt   raw results
    --report out.md       pretty report for your writeup
    --shot                chromium screenshot of every open hit(screenshot krdni chromiumn bo har sarkawtnek)
    --resume              skip urls already done in the last run(skip krdninaw urlanay la kota jar taqy krawnatawa<la kate wastandni toolka la haman shwenawa das pe bka>)
    -v                    show dead/soft hits too(hamu hawl ekt pshanba)



wordlists live in `wordlists/`, edit them however you want.
wordlistakan la `wordlists/`, atwani edit yan kai ba har jore ka atawe..

be responsible
