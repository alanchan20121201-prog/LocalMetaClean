# Why a privacy cleaner for files you are about to share

A photo is rarely just a picture. The moment a phone or camera writes a JPEG,
it also writes a second, invisible document next to the pixels: the GPS
coordinates where the picture was taken, the exact camera model and serial
number, the time of day, sometimes the owner's name and a note typed into a
phone. A PDF carries the author's name, the software that produced it, custom
company fields, an XMP packet with the creator, and, if it was edited several
times, a record of its earlier revisions that can often be recovered. Most of
this is never shown by the viewer you are looking at, yet all of it travels
with the file when you email it, post it to a chat group, or upload it to a
shared drive.

This is not a hypothetical risk. Locations have been recovered from photos
posted by people who did not want their home address known. Schools and
organisations publish PDFs that still contain the author's internal account
name. A report that went through three drafts can carry its earlier versions
inside the same file. Removing such data is a basic digital self-defence skill,
and it should be as easy as ticking a box, not as hard as learning a command
line tool with a dozen switches.

That is why LocalMetaClean exists. It is a small, free, MIT-licensed utility
that shows you what metadata a file contains, tells you plainly which fields
are risky, and writes a clean copy next to the original. It handles the four
formats most people actually share before an event, a class or a meeting:
JPG, PNG, WebP and PDF.

Three design choices define the project.

**It runs entirely on your computer.** There is no server, no account, no
upload and no telemetry. A tool that promises to remove personal data would
lose all credibility if it asked you to hand that data to a stranger first.
The application is ordinary Python: Pillow reads and rewrites images, pypdf
reads and rewrites PDFs, Tkinter draws the window, and nothing in the code
opens a network connection.

**It tells you what it is doing.** Before cleaning, the tool lists the fields
it found and marks the risky ones, so you can see that a photo really contains
your GPS position, or that a PDF has a custom "Company" field. After cleaning,
it re-opens the new file, lists what was removed and what was kept, and warns
you when an operation has trade-offs (a JPEG must be re-encoded, an ICC colour
profile is preserved so colours do not shift). It never pretends to be magic.

**It is honest about its limits.** LocalMetaClean is not a legal compliance
tool and does not claim to erase every byte that could ever be considered
metadata. It removes the fields it knows about, verifies that they are gone
from the output, and documents exactly what is covered and what is not. Image
pixels are re-encoded, PDFs are rewritten; some formats such as video, Office
documents, HEIC and animated images are out of scope for the first version.
Knowing the boundary is part of being trustworthy.

The interface uses the language of the operating system when it can, and
says so when it falls back to English. It works on Windows through a
double-clickable executable built with PyInstaller, and from any system with
Python through a small command line interface that can process whole folders.
The source is short on purpose: a few core modules with no UI dependencies, a
thin command line wrapper, a thin Tkinter window, and tests that create their
own sample files. A teacher can inspect it, a student can extend it, and a
community group can hand out the executable without asking for an email
address.

Metadata is not a bug to be exploited; it is a normal feature of formats that
once assumed files stayed on your own machine. Sharing a file today means
assuming it will be copied, indexed and stored elsewhere. LocalMetaClean is
the small step between taking a picture and pressing "send": look at what is
inside, decide what should stay, and keep the rest at home.
