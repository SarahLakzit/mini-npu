# DigitalOcean cleanup record

Cleanup performed on 2026-12-04 after the local evidence inventory was confirmed.

## Authorized deletion

- Droplet: `mini-npu-physical-01`
- Droplet ID: `626440063`
- Recorded public IPv4: `137.184.116.28`
- The console identity, region, operating system, IP address, and price were checked before deletion.
- The exact Droplet name was entered in the irreversible-deletion dialog.
- DigitalOcean displayed **“Droplet deleted successfully.”**
- The account audit displayed `droplet.destroy` for resource ID `626440063`.
- The uploaded SSH public key named `mini-npu-physical-01` was then deleted. DigitalOcean displayed **“SSH Key successfully deleted.”**
- No local file, local SSH private key, payment setting, or unrelated cloud resource was deleted or changed.

## Post-deletion inventory

| Resource/category | Observed console state |
|---|---|
| Project resources | `first-project`: **0 resources** |
| Active Droplets | None; the volume and backup pages also reported no active Droplets |
| Cloud firewalls | “You don’t have any firewalls.” No firewall deletion was needed |
| Reserved IPs | “Looks like you have no Reserved IPs.” |
| Block-storage volumes | None |
| Volume snapshots | “No Snapshots yet” |
| Droplet backups | None |
| Droplet snapshots | None |
| Custom images | None |
| Personal access tokens | No access tokens; no Mini-NPU API token exists |
| Projected monthly spend | **$0.00** on the account dashboard after cleanup |

No Mini-NPU snapshot, image, volume, backup, reserved IP, firewall, API token, Droplet, or other project resource remained in the inspected console inventories. No unexpected resource was deleted.

## Billing reconciliation status

The billing page explicitly states that its information is updated daily. Billing History displayed **“You have no billing history.”** Therefore a final invoice was not available for reconciliation at cleanup time. The server was permanently deleted anyway; it was not kept running while waiting for billing.

When DigitalOcean posts the December 2026 invoice, compare its Droplet line item with the authorized `mini-npu-physical-01` lifetime (creation at 2026-12-04 12:34 p.m. EST through the recorded `droplet.destroy` event) and the displayed $0.071/hour plan price. Confirm that there are no post-deletion compute charges and no Mini-NPU add-on, snapshot, volume, backup, reserved-IP, or other resource charges. Taxes, credits, currency conversion, and provider rounding must be distinguished from the resource subtotal.

**Unresolved:** final invoice reconciliation is pending provider posting; this is a billing-record limitation, not an active-server issue.
