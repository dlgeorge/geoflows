function applyfigproperties(fp)

fig = gcf;
set(fig,'Units','pixels','Color','w');

p = get(fig,'Position');
if isempty(fp.Position)
    x = p(1); y = p(2);
else
    x = fp.Position(1); y = fp.Position(2);
end

set(fig,'Position',[x y fp.Width fp.Height]);
set(fig,'PaperPositionMode','auto');
end

