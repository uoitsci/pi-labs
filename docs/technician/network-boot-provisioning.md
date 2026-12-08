# Provisioning Raspberry Pi boards for network boot

This guide describes how to provision new Raspberry Pi 5 boards to boot from the network instead of a local microSD card. The process involves two main steps: preparing a microSD card with the network boot firmware, and using that card to flash new boards.

## Part one: prepare the microSD card

Before flashing any boards, you must prepare a microSD card with the network boot firmware image. You can reuse this card to provision many Raspberry Pi boards.

### Requirements

- A microSD card (any size; the image is small)
- A microSD card reader connected to your computer
- Raspberry Pi Imager software installed

### Steps

1. Insert the microSD card into the card reader.

2. Open **Raspberry Pi Imager**.

3. Select **Raspberry Pi 5** from the device list.

4. Click **Next**.

5. Scroll down and select **Misc utility images**.

6. Select **Bootloader (Pi 5 family)**.

7. Select **Network Boot**.

8. Click **Next**.

9. Select the inserted microSD card from the storage list.

10. Click **Next**.

11. Review the summary, then click **Write** to begin.

12. Wait for the tool to download, write, and verify the image.

## Part two: flash the network boot firmware

Use the prepared microSD card to update the firmware on each Raspberry Pi board.

### Requirements

- The microSD card prepared in part one
- A Raspberry Pi 5 board to provision
- A display connected via HDMI
- A power supply for the Raspberry Pi

### Steps

1. Connect the Raspberry Pi board to a display using an HDMI cable.

2. Insert the microSD card into the Raspberry Pi.

3. Connect the power cable to the Raspberry Pi.

4. Watch the screen for the result:
   - **Green screen (success)**: The firmware flashed successfully. The board can now boot from the network.
   - **Red screen (failure)**: The flash process did not complete. See troubleshooting below.

5. Once successful, disconnect power and remove the microSD card.

6. The board can now boot from the network.

## Troubleshooting

### Red screen during flash

If the screen turns red, the firmware update did not complete. Try the following:

- Ensure the microSD card is fully inserted.
- Re-flash the microSD card using Raspberry Pi Imager.
- Try a different microSD card.
- Verify the Raspberry Pi board is a Pi 5 (this firmware is specific to the Pi 5 family).

### No display output

- Confirm the display is connected and powered on.
- Try a different HDMI cable or port.
- Ensure the microSD card is properly inserted before applying power.
