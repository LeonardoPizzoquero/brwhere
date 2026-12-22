---
name: brwhere
description: Read, check or complete Brazilian addresses with the brwhere MCP tools. Use when the user gives an address in Brazil in free text and needs its parts, the CEP, the neighbourhood or the coordinates, asks whether an address exists, or wants to clean an address spreadsheet.
---

# Check Brazilian addresses with brwhere

1. Call `find_address(address, city)` with the address as the person wrote it. Put the city at the end of
   the text or in `city`.
2. If the answer says "city not installed", call `install_city` with the name it gives, and try again.
   Large cities take minutes: tell the person before.
3. Read `confidence` before using the answer:
   - `high`: use it.
   - `medium` or `low`: read `warnings`, show the other `matches`, and ask the person which one it is.
   - `none`: say that it was not found. The register is from 2022, so the street may be new.
4. **Never make up a CEP** or complete one from memory.
5. For a spreadsheet, use the command line: `brwhere check file.csv -c address -c city`.

To only split a text into street, number, complement and neighbourhood, use `read_address`.
