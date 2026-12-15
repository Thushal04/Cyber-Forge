import random, sys
from datetime import datetime, timedelta

random.seed(42)
HOSTS = ["HIS-DB01", "PACS-SRV", "NURSE-PC-07", "NURSE-PC-12",
         "DOC-PC-03", "BILLING-PC-01", "BACKUP-SRV", "WEB-PORTAL", "AD-DC01"]
USERS = ["dr.rao", "nurse.meena", "admin", "billing.sam", "lab.tech1"]
ATTACKER = "185.220.101.47"

NOISE = [
    "INFO {h} auth: login success user={u} src=10.0.0.{n}",
    "INFO {h} http: GET /patient/records 200 user={u}",
    "INFO {h} backup: scheduled job completed",
    "INFO {h} system: service health check OK",
    "INFO {h} auth: logout user={u}",
    "WARN {h} auth: single failed login user={u} src=10.0.0.{n}",
    "INFO {h} dns: query hospital-update.local resolved",
]

ATTACK = [
    "WARN WEB-PORTAL auth: 40 failed logins user=admin src=%s" % ATTACKER,
    "INFO WEB-PORTAL auth: login success user=admin src=%s" % ATTACKER,
    "ALERT WEB-PORTAL http: GET /patient/search?id=1' OR '1'='1 -- (SQL injection) src=%s" % ATTACKER,
    "ALERT WEB-PORTAL upload: shell.php uploaded to /uploads src=%s" % ATTACKER,
    "WARN WEB-PORTAL process: cmd.exe spawned by w3wp.exe",
    "ALERT DOC-PC-03 process: powershell -enc JABzAD0ATgBlAHcA... (encoded command)",
    "ALERT AD-DC01 account: new admin account svc_backup2 created",
    "ALERT HIS-DB01 smb: lateral login from WEB-PORTAL using svc_backup2",
    "ALERT PACS-SRV smb: lateral login from WEB-PORTAL using svc_backup2",
    "ALERT BACKUP-SRV process: vssadmin delete shadows /all /quiet",
    "ALERT BACKUP-SRV backup: backup repository deleted",
    "CRITICAL HIS-DB01 filesystem: 4,000 files renamed to .locked in 60s",
    "CRITICAL PACS-SRV filesystem: 2,500 files renamed to .locked in 45s",
    "CRITICAL HIS-DB01 file: README_DECRYPT.txt created (ransom note)",
    "ALERT HIS-DB01 network: 2.3GB outbound to %s port 443" % ATTACKER,
]

def generate(n):
    n = max(n, len(ATTACK) + 10)
    attack_pos = sorted(random.sample(range(n), len(ATTACK)))
    t = datetime(2026, 12, 15, 2, 0, 0)
    lines, a = [], 0
    for i in range(n):
        t += timedelta(seconds=random.randint(1, 6))
        if a < len(ATTACK) and i == attack_pos[a]:
            msg = ATTACK[a]; a += 1
        else:
            msg = random.choice(NOISE).format(
                h=random.choice(HOSTS), u=random.choice(USERS), n=random.randint(2, 200))
        lines.append(f"{t:%Y-%m-%d %H:%M:%S} {msg}")
    return lines

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    with open(f"attack_logs_{n}.txt", "w") as f:
        f.write("\n".join(generate(n)))
    print(f"Wrote attack_logs_{n}.txt")