# Before and after each fix, as AppMap recorded it

For every fix shown in the video: the recorded behavior before it (the finding), the code change, and the
recorded behavior after it, on the `appmap-fix` branch. The `.html` versions are the same
diagrams as standalone pages. Recordings are in `../evidence/` (before) and `../fix-evidence/` (after).

## 1. The live attack log doesn't open

**Before the fix:** The live attack log doesn't open ([page](1-streams-before.html))

![Before the fix: The live attack log doesn't open](1-streams-before.png)

**The fix:** Let WebSockets reach the stream's own check

![The fix: Let WebSockets reach the stream's own check](1-streams-fix.png)

**After the fix:** The live attack log opens

![After the fix: The live attack log opens](1-streams-after.png)

## 2. The folder check matches the start of a name

**Before the fix:** The folder check matches the start of a name ([page](2-folder-check-before.html))

![Before the fix: The folder check matches the start of a name](2-folder-check-before.png)

**The fix:** Compare whole folders

![The fix: Compare whole folders](2-folder-check-fix.png)

**After the fix:** The sibling folder is refused

![After the fix: The sibling folder is refused](2-folder-check-after.png)

## 3. Redirects are followed to any address

**Before the fix:** Redirects are followed to any address ([page](3-redirects-before.html))

![Before the fix: Redirects are followed to any address](3-redirects-before.png)

**The fix:** Follow same-host redirects only

![The fix: Follow same-host redirects only](3-redirects-fix.png)

**After the fix:** The redirect is refused

![After the fix: The redirect is refused](3-redirects-after.png)

## 4. The same redirect, in two more places

**Before the fix:** The same redirect, in two more places

![Before the fix: The same redirect, in two more places](4-live-probe-before.png)

**The fix:** One safe client for all three

![The fix: One safe client for all three](4-live-probe-fix.png)

**After the fix:** The live probe stays put

![After the fix: The live probe stays put](4-live-probe-after.png)
