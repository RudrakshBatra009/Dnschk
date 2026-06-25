# dnschk
Writing this part myself too so it don't get flagged as ai readme again.
dnschk is a small CLI tool i made for checking if a domain gives same result across different DNS resolvers like google, cloudflare, quad9 etc. I made this after wasting almost a full day thinking my DNS was not propagating properly and it turned out to be just one resolver holding a old cached record while every other resolver had already updated. Running dig separately for each resolver one by one was getting annoying so dnschk just checks all of them together at same time and tells you clearly if any of them is not matching. I don't know if you guys also run into this kind of issue but for me it happens way too often so i mainly built this tool for myself and now i use it as a global command on my system.
## Features
- Query A, AAAA, CNAME, MX, TXT, NS records
- Checks against google, cloudflare, quad9 and opendns by default
- Auto detects and adds your system's own resolver too
- Add your own custom resolver if you want
- Shows clear mismatch when resolvers don't agree
- Works good for CI / scripts using --fail-on-mismatch
- No external service, just plain DNS queries
- Works on Windows, Linux and macOS
## Usage
Basic check:
```
dnschk example.com
```
Check specific record types:
```
dnschk example.com -t A -t MX
```
Add a custom resolver:
```
dnschk example.com --resolver work=10.0.0.1
```
Skip the built-in resolvers:
```
dnschk example.com --no-defaults --resolver custom=4.4.4.4
```
Skip local resolver detection:
```
dnschk example.com --no-local
```
Show timing and extra info:
```
dnschk example.com -v
```
Use in scripts / CI:
```
dnschk example.com --fail-on-mismatch
```
Exits with status 2 if any resolvers disagree, so you can catch it before it becomes a support ticket.
Combine multiple options:
```
dnschk example.com -t A -t TXT --resolver office=192.168.1.1 -v
```
## Example output
```
dnschk
querying 5 resolvers for 3 record type(s)...
dnschk - example.com
A        [OK]
  google       (8.8.8.8)      93.184.216.34
  cloudflare   (1.1.1.1)      93.184.216.34
  quad9        (9.9.9.9)      93.184.216.34
  opendns      (208.67.222.222)  93.184.216.34
  local        (192.168.1.1)  93.184.216.34
MX       [MISMATCH]
  google       (8.8.8.8)      10 mail.example.com
  cloudflare   (1.1.1.1)      10 mail.example.com
  quad9        (9.9.9.9)      no records
  opendns      (208.67.222.222)  10 mail.example.com
  local        (192.168.1.1)  10 mail.example.com
TXT      [OK]
  google       (8.8.8.8)      no records
  cloudflare   (1.1.1.1)      no records
  quad9        (9.9.9.9)      no records
  opendns      (208.67.222.222)  no records
  local        (192.168.1.1)  no records
⚠ resolvers disagree on at least one record type
```
## Setup
Needs dnspython:
```
pip install -r requirements.txt
```
### macOS / Linux
```
mkdir -p ~/.local/bin
cp dnschk.py ~/.local/bin/dnschk
chmod +x ~/.local/bin/dnschk
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
```
On Linux with bash, swap `~/.zshrc` for `~/.bashrc`.
### Windows
```
mkdir C:\tools
copy dnschk.py C:\tools\
```
Create `C:\tools\dnschk.bat`:
```
@echo off
python "%~dp0dnschk.py" %*
```
Add it to your PATH:
```
setx PATH "%PATH%;C:\tools"
```
Reopen your terminal afterward.
