
function printpng(fname)
%PRINTPNG Export PNG matching on-screen figure pixel size (WYSIWYG).

if ~endsWith(fname,'.png')
    out = [fname '.png'];
else
    out = fname;
end

fig = gcf;

% stash
oldUnits = get(fig,'Units');
oldPPM   = get(fig,'PaperPositionMode');

% Make print respect the on-screen figure geometry
set(fig,'Units','pixels');
set(fig,'PaperPositionMode','auto');

% -r0 uses screen resolution (ties to pixels)
print(fig, out, '-dpng', '-r0');

% restore
set(fig,'PaperPositionMode',oldPPM);
set(fig,'Units',oldUnits);
end
