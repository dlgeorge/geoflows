function printpng_web(fname)
%PRINTPNG_WEB Legacy fixed paper-size export (web/thumbnail style).

if ~endsWith(fname,'.png')
    out = [fname '.png'];
else
    out = fname;
end

set(gcf,'PaperUnits','inches','PaperPosition',[0 0 16 10.667]);
print(gcf, out, '-dpng');
end
