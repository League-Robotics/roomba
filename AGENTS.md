# Working in this repository

Read [README.md](README.md) first.

- **The inventory is the list of robots.** `ansible/inventory/hosts.ini`
  (name, address) and `host_vars/<name>.yml` (`pi_model`) are the only place
  a robot's name and address are written; the image scripts read them.
- **Robot names come from busboom-home-network.** Take a free monster name
  from its `docs/naming-schemes.md`, and record the allocation there too.
- **Writing a card erases a disk.** Run `image/write-card.sh --detect`, show
  the user the candidate device, and get explicit confirmation of the exact
  `/dev/diskN` before writing. Never pick one silently.
- **No secrets in the repo.** The Wi-Fi password and `jtl` password come from
  the environment or busboom-home-network's `.env`. Images in `build/` contain
  them: never commit `build/` or any `.img`.
- Make changes on the Pis with Ansible (`ansible/playbooks/`), not by hand.
