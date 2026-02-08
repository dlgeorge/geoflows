function apply_figure_config(cfg)

fig = gcf;

% ---- global figure font defaults ----
ff = getfield_default(cfg,'figure',struct());
ffont = getfield_default(ff,'font',struct());

fname = getfield_default(ffont,'name',[]);
fsize = getfield_default(ffont,'size',[]);

if ~isempty(fname)
    try
        set(fig,'DefaultAxesFontName',char(fname));
        set(fig,'DefaultTextFontName',char(fname));
    catch
    end
end

if ~isempty(fsize)
    try
        set(fig,'DefaultAxesFontSize',double(fsize));
        set(fig,'DefaultTextFontSize',double(fsize));
    catch
    end
end

% (rest of apply_figure_config follows...)
end
