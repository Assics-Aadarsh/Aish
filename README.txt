# HOW TO CHANGE YOUR IMAGE

Follow these simple steps to use your own image in this project.

## STEP 1 — Open the Project in VS Code

1. Extract the ZIP file to your computer.
2. Open Visual Studio Code.
3. Click on File → Open Folder.
4. Select the extracted project folder.
5. You will see the project files in the Explorer panel.

## STEP 2 — Prepare Your Image

1. Select the photo you want to use.
2. Rename your image to:

   `source.png`

3. Make sure the image is in PNG format.
4. Copy your new image.
5. In VS Code Explorer, locate the existing `source.png` file.
6. Replace the existing file with your new image.
7. If prompted, click Replace.

## STEP 3 — Regenerate Portrait Data

IMPORTANT: Replacing the image alone is not enough.

This project uses pre-generated image data stored in `portrait-data.js`.

To apply your new image, you must regenerate `portrait-data.js` using the original portrait generation/batch builder tool.

The generation script is not included in this project folder.

After generating the new portrait data, replace the existing `portrait-data.js` with the newly generated file.

## STEP 4 — Run the Project

1. Open VS Code.
2. Install the Live Server extension if you haven't already.
3. Right-click on `index.html`.
4. Select Open with Live Server.
5. Your updated project will open in your browser.

## IMPORTANT NOTES

- Keep all project files inside the same folder.
- Do not rename `index.html`, `wallpaper.js`, `styles.css` or `portrait-data.js`.
- Always keep the image filename as `source.png`.
- Do not delete any project files.
- A new image requires newly generated portrait data.
- Save all changes before running the project.

Enjoy using your own image!