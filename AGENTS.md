# Working in this repository

Read [README.md](README.md) first.

- **The inventory is the list of robots.** `ansible/inventory/hosts.ini`
  (Pi name, Pi address) and `host_vars/<pi>.yml` (`pi_model`, `robot_name`,
  `robot_ip`) are the only place names and addresses are written; the image
  scripts read them.
- **Names come from busboom-home-network.** The robot gets a monster name,
  its Pi a Norse name; never give the Pi the monster name. Record both in
  that repo's `docs/naming-schemes.md` and DNS hosts file.
- **Writing a card erases a disk.** Run `image/write-card.sh --detect`, show
  the user the candidate device, and get explicit confirmation of the exact
  `/dev/diskN` before writing. Never pick one silently.
- **No secrets in the repo.** `DEFAULT_USER`/`DEFAULT_PASSWORD` live
  SOPS-encrypted in `config/` (`dotconfig load` writes `.env`); the Wi-Fi
  password comes from busboom-home-network's `.env`. Images in `build/` contain
  them: never commit `build/` or any `.img`.
- Make changes on the Pis with Ansible (`ansible/playbooks/`), not by hand.
