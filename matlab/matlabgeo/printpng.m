function printpng(fname)
%PRINTPNG Export PNG matching on-screen figure pixel size (WYSIWYG).

% Accept bare names like 'frame00000'
if ~endsWith(fname,'.png')
    out = [fname '.png'];
else
    out = fname;
end

fig = gcf;

% Make print respect the on-screen figure geometry
set(fig,'Units','pixels');
set(fig,'PaperPositionMode','auto');
set(fig,'InvertHardcopy','off');  % keep white background etc.

% -r0 uses screen resolution (ties to pixels)
print(fig, out, '-dpng', '-r0');
end
