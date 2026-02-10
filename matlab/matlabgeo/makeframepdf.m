% MAKEFRAMEPDF produces a .pdf file of the current frame.
% Mirrors MAKEFRAMEPNG naming: frame00000.pdf, frame00001.pdf, etc.
%
% Expects variable Frame in workspace.
%
% Reads (optionally) from base workspace:
%   plotcfg.figure.save.pdf_mode   = "image" | "vector" | "hybrid_text"
%   plotcfg.figure.save.pdf_hybrid.merge_now  (bool, hybrid_text only)
%   plotcfg.figure.save.pdf_hybrid.keep_parts (bool, hybrid_text only)
%   plotcfg.figure.save.dbg_on     (bool; optional)
%
% Output:
%   - image:       frame00000.pdf
%   - vector:      frame00000.pdf
%   - hybrid_text: frame00000_bg.pdf + frame00000_txt.pdf
%                 and (if merge_now) frame00000.pdf

framest = num2str(Frame);
while (size(framest,2)) < 5
    framest = ['0', framest];
end
fname = ['frame' framest];      % no extension

fig = gcf;

% ---------------- defaults ----------------
pdf_mode   = "image";
merge_now  = false;
keep_parts = true;
dbg_on     = false;

% ---------------- read plotcfg ----------------
try
    if evalin('base','exist(''plotcfg'',''var'')')
        pc = evalin('base','plotcfg');
        if isstruct(pc) && isfield(pc,'figure') && isstruct(pc.figure) && ...
           isfield(pc.figure,'save') && isstruct(pc.figure.save)

            savecfg = pc.figure.save;

            if isfield(savecfg,'dbg_on') && ~isempty(savecfg.dbg_on)
                dbg_on = logical(savecfg.dbg_on);
            end

            if isfield(savecfg,'pdf_mode') && ~isempty(savecfg.pdf_mode)
                pdf_mode = lower(string(savecfg.pdf_mode));
            elseif isfield(savecfg,'pdf_content_type') && ~isempty(savecfg.pdf_content_type)
                ct = lower(string(savecfg.pdf_content_type));
                if ct == "vector"
                    pdf_mode = "vector";
                else
                    pdf_mode = "image";
                end
            end

            if isfield(savecfg,'pdf_hybrid') && isstruct(savecfg.pdf_hybrid)
                hy = savecfg.pdf_hybrid;
                if isfield(hy,'merge_now') && ~isempty(hy.merge_now)
                    merge_now = logical(hy.merge_now);
                end
                if isfield(hy,'keep_parts') && ~isempty(hy.keep_parts)
                    keep_parts = logical(hy.keep_parts);
                end
            end
        end
    end
catch
end

if pdf_mode ~= "image" && pdf_mode ~= "vector" && pdf_mode ~= "hybrid_text"
    pdf_mode = "image";
end

dbg(sprintf('makeframepdf: Frame=%d mode=%s merge_now=%d keep_parts=%d', Frame, pdf_mode, merge_now, keep_parts));

% ---------------- page = figure (WYSIWYG) ----------------
oldUnits = get(fig,'Units');
set(fig,'Units','pixels');
pos_px = get(fig,'Position');   % [x y w h] px
wpx = pos_px(3); hpx = pos_px(4);

dpi = get(0,'ScreenPixelsPerInch');
win = wpx / dpi;
hin = hpx / dpi;

set(fig,'PaperUnits','inches');
set(fig,'PaperPositionMode','manual');
set(fig,'PaperPosition',[0 0 win hin]);
set(fig,'PaperSize',[win hin]);
set(fig,'InvertHardcopy','off');

% ---------------- export ----------------
switch pdf_mode

    case "image"
        dbg('makeframepdf: print -dpdf -opengl');
        print(fig, fname, '-dpdf', '-opengl');

    case "vector"
        outfile = [fname '.pdf'];
        if exist('exportgraphics','file') == 2
            try
                dbg('makeframepdf: exportgraphics ContentType=vector');
                exportgraphics(fig, outfile, 'ContentType','vector');
                set(fig,'Units',oldUnits);
                return
            catch
                % fall through to painters
            end
        end
        dbg('makeframepdf: print -dpdf -painters');
        print(fig, fname, '-dpdf', '-painters');

    case "hybrid_text"
        bgbase = [fname '_bg'];

        % --- pick axes handles ---
        ax_map  = pick_main_axes_for_bg(fig);
        ax_cbar = findall(fig,'Type','axes','Tag','DCLAW_PLOT15_COLORBAR_AX');
        if isempty(ax_cbar) || ~ishghandle(ax_cbar)
            ax_cbar = pick_colorbar_axes_fallback(fig, ax_map);
        end
        if ~isempty(ax_cbar), ax_cbar = ax_cbar(1); else, ax_cbar = []; end

        % --- stash states ---
        st_text = plot15_hide_all_text(fig);    % hide all text + blank ticklabels/labels
        st_map  = stash_axes_for_bg(ax_map);
        st_cbar = [];
        if ~isempty(ax_cbar) && ishghandle(ax_cbar)
            st_cbar = stash_axes_for_bg(ax_cbar);
        end

        % guaranteed restore even if print errors
        c = onCleanup(@() local_restore(fig, ax_map, ax_cbar, st_map, st_cbar, st_text)); %#ok<NASGU>

        % --- hide axes for _bg (hardcopy-safe) ---
        hide_axes_for_bg(ax_map);
        if ~isempty(ax_cbar) && ishghandle(ax_cbar)
            hide_axes_for_bg(ax_cbar);
        end
        drawnow;

        dbg('makeframepdf: printing _bg with -opengl ...');
        print(fig, bgbase, '-dpdf', '-opengl');  % frameXXXXX_bg.pdf
        dbg('makeframepdf: _bg print complete.');

        % --- overlay with vector text ---
        dbg('makeframepdf: running makeframepdf_overlay -> _txt.pdf');
        makeframepdf_overlay;                   % frameXXXXX_txt.pdf

        % --- merge optionally ---
        if merge_now
            dbg('makeframepdf: merging via makeframepdf_merge');
            makeframepdf_merge;
            if ~keep_parts
                try, delete([bgbase '.pdf']); catch, end
                try, delete([fname '_txt.pdf']); catch, end
            end
        end
end

% restore figure units
set(fig,'Units',oldUnits);

% ALSO: suppress the "mystery left axis bar with ticks" for the on-screen
% figure (and thus for PNGs) if it exists in the normal state.
try
    ax_map_final = pick_main_axes_for_bg(fig);
    suppress_axis_axle_lines(ax_map_final);
catch
end

% ======================================================================
% ============================ helpers =================================
% ======================================================================

function dbg(msg)
    if evalin('caller','dbg_on')
        fprintf('[makeframepdf dbg_on] %s\n', msg);
    end
end

function st = plot15_hide_all_text(fig)
% Hide all text objects + blank tick labels/axis labels for background export.
st = struct();

st.text = findall(fig,'Type','text');
st.text_visible = {};
if ~isempty(st.text)
    try, st.text_visible = get(st.text,'Visible'); catch, st.text_visible = {}; end
    try, set(st.text,'Visible','off'); catch, end
end

axs = findall(fig,'Type','axes');
st.ax = axs;
st.ax_state = cell(numel(axs),1);

for i = 1:numel(axs)
    ax = axs(i);
    s = struct();
    try
        s.XTickLabel = get(ax,'XTickLabel');
        s.YTickLabel = get(ax,'YTickLabel');
        s.XTickLabelMode = get(ax,'XTickLabelMode');
        s.YTickLabelMode = get(ax,'YTickLabelMode');
        s.XLabelString = get(get(ax,'XLabel'),'String');
        s.YLabelString = get(get(ax,'YLabel'),'String');
        s.TitleString  = get(get(ax,'Title'),'String');
    catch
    end

    try, set(ax,'XTickLabel',[],'YTickLabel',[]); catch, end
    try, set(get(ax,'XLabel'),'String',''); catch, end
    try, set(get(ax,'YLabel'),'String',''); catch, end
    try, set(get(ax,'Title'),'String',''); catch, end

    st.ax_state{i} = s;
end
end

function plot15_restore_all_text(fig, st)
% Restore text/ticks after background export.
try
    if isfield(st,'text') && ~isempty(st.text) && ~isempty(st.text_visible)
        for k = 1:numel(st.text)
            try, set(st.text(k),'Visible',st.text_visible{k}); catch, end
        end
    end
catch
end

try
    axs = st.ax;
    for i = 1:numel(axs)
        ax = axs(i);
        s = st.ax_state{i};
        try, set(ax,'XTickLabelMode',s.XTickLabelMode); catch, end
        try, set(ax,'YTickLabelMode',s.YTickLabelMode); catch, end
        try, set(ax,'XTickLabel',s.XTickLabel); catch, end
        try, set(ax,'YTickLabel',s.YTickLabel); catch, end
        try, set(get(ax,'XLabel'),'String',s.XLabelString); catch, end
        try, set(get(ax,'YLabel'),'String',s.YLabelString); catch, end
        try, set(get(ax,'Title'),'String', s.TitleString);  catch, end
    end
catch
end
end

function ax = pick_main_axes_for_bg(fig)
% Pick the "map" axes: largest axes that's not the PlotType15 colorbar axes.
axs = findall(fig,'Type','axes');
ax = [];
bestA = -inf;
for i = 1:numel(axs)
    tg = "";
    try, tg = string(get(axs(i),'Tag')); catch, end
    if tg == "DCLAW_PLOT15_COLORBAR_AX"
        continue
    end
    try
        p = get(axs(i),'Position');
        a = p(3)*p(4);
        if a > bestA
            bestA = a;
            ax = axs(i);
        end
    catch
    end
end
if isempty(ax) || ~ishghandle(ax)
    ax = gca;
end
end

function st = stash_axes_for_bg(ax)
% Stash minimal + robust state so we can truly turn axes off for hardcopy.
st = struct();
if isempty(ax) || ~ishghandle(ax), return; end
st.Visible = ax.Visible;
try, st.Box = ax.Box; catch, end
try, st.XColor = ax.XColor; st.YColor = ax.YColor; st.ZColor = ax.ZColor; catch, end
try, st.TickLength = ax.TickLength; catch, end
% also stash axle line styles/colors in case caller wants them
try, st.YRulerAxleVisible = ax.YRuler.Axle.Visible; catch, end
try, st.XRulerAxleVisible = ax.XRuler.Axle.Visible; catch, end
end

function hide_axes_for_bg(ax)
% Strong hide for background export.
if isempty(ax) || ~ishghandle(ax), return; end
ax.Visible = 'off';
try, ax.Box = 'off'; catch, end
try, ax.TickLength = [0 0]; catch, end
try, ax.XGrid='off'; ax.YGrid='off'; ax.ZGrid='off'; catch, end
end

function restore_axes_for_bg(ax, st)
if isempty(ax) || ~ishghandle(ax) || isempty(st), return; end
try, ax.Visible = st.Visible; catch, end
try, ax.Box = st.Box; catch, end
try, ax.XColor = st.XColor; ax.YColor = st.YColor; ax.ZColor = st.ZColor; catch, end
try, ax.TickLength = st.TickLength; catch, end
end

function suppress_axis_axle_lines(ax)
% Hide the axis "axle line" (the vertical bar) while keeping tick labels.
if isempty(ax) || ~ishghandle(ax), return; end

% YRuler axle
try, ax.YRuler.Axle.Visible   = 'off'; end
try, ax.YRuler.Axle.LineStyle = 'none'; end
try, ax.YRuler.Axle.LineWidth = eps; end
try, ax.YRuler.Axle.Color     = 'none'; end

% YAxis axle (some versions draw from here)
try
    if isprop(ax,'YAxis') && ~isempty(ax.YAxis)
        for k = 1:numel(ax.YAxis)
            if isprop(ax.YAxis(k),'Axle') && ~isempty(ax.YAxis(k).Axle)
                try, ax.YAxis(k).Axle.Visible   = 'off'; end
                try, ax.YAxis(k).Axle.LineStyle = 'none'; end
                try, ax.YAxis(k).Axle.LineWidth = eps; end
                try, ax.YAxis(k).Axle.Color     = 'none'; end
            end
        end
    end
catch
end

% Optional: do X too (harmless)
try, ax.XRuler.Axle.Visible   = 'off'; end
try, ax.XRuler.Axle.LineStyle = 'none'; end
try, ax.XRuler.Axle.LineWidth = eps; end
try, ax.XRuler.Axle.Color     = 'none'; end
end

function local_restore(fig, ax_map, ax_cbar, st_map, st_cbar, st_text)
% restore axes, restore text, then re-suppress axle lines in normal state
try, restore_axes_for_bg(ax_map, st_map); catch, end
try
    if ~isempty(ax_cbar) && ishghandle(ax_cbar) && ~isempty(st_cbar)
        restore_axes_for_bg(ax_cbar, st_cbar);
    end
catch
end
try, plot15_restore_all_text(fig, st_text); catch, end

% After restore, kill the unwanted axle line again for the normal display.
try, suppress_axis_axle_lines(ax_map); catch, end

drawnow;
end

function axc = pick_colorbar_axes_fallback(fig, ax_map)
axc = [];
axs = findall(fig,'Type','axes');
best = [];
bestScore = inf;
for i = 1:numel(axs)
    ax = axs(i);
    if ~ishghandle(ax) || ax == ax_map, continue; end
    p = get(ax,'Position'); % normalized
    score = abs(p(1) - 0.90) + 10*abs(p(3) - 0.015);
    if p(3) < 0.06 && p(1) > 0.70
        if score < bestScore
            bestScore = score;
            best = ax;
        end
    end
end
axc = best;
end
