% MAKEFRAMEPDF_OVERLAY creates a vector-text-only PDF overlay for the current frame.
% Output: frame00000_txt.pdf
%
% Includes:
%   - map text objects (time, params, scalebar text, gauge labels, etc.)
%   - map axis tick labels (if enabled on the source axes)
%   - PlotType15 colorbar tick labels + colorbar label (Tag=DCLAW_PLOT15_CBAR_LABEL)
%
% Expects variable Frame in workspace.

framest = num2str(Frame);
while(size(framest,2))<5
    framest = ['0',framest];
end
base = ['frame' framest];

fig_src = gcf;

% ---- locate axes ----
axs = findall(fig_src,'Type','axes');

% colorbar axes (PlotType15)
ax_cb_src = [];
for i = 1:numel(axs)
    tg = "";
    try, tg = string(get(axs(i),'Tag')); catch, end
    if tg == "DCLAW_PLOT15_COLORBAR_AX"
        ax_cb_src = axs(i);
        break
    end
end

% main map axes = largest non-colorbar axes
bestA = -inf; ax_map_src = [];
for i = 1:numel(axs)
    a = axs(i);
    tg = "";
    try, tg = string(get(a,'Tag')); catch, end
    if tg == "DCLAW_PLOT15_COLORBAR_AX"
        continue
    end
    try
        p = get(a,'Position');
        area = p(3)*p(4);
        if area > bestA
            bestA = area;
            ax_map_src = a;
        end
    catch
    end
end
if isempty(ax_map_src) || ~ishghandle(ax_map_src)
    ax_map_src = gca;
end

% ---- overlay figure matches pixel geometry ----
% ---- overlay figure matches pixel geometry (EXPORT-SAFE) ----
oldUnits = get(fig_src,'Units');
set(fig_src,'Units','pixels');
pos_px = get(fig_src,'Position');     % [x y w h] px

dpi = get(0,'ScreenPixelsPerInch');   % screen DPI used to map px -> inches
win = pos_px(3)/dpi;
hin = pos_px(4)/dpi;

% ---- overlay figure matches pixel geometry ----
oldUnits = get(fig_src,'Units');
set(fig_src,'Units','pixels');
pos_px = get(fig_src,'Position');     % [x y w h] px

dpi = get(0,'ScreenPixelsPerInch');
win = pos_px(3)/dpi;
hin = pos_px(4)/dpi;

fig_ov = figure('Visible','off');
set(fig_ov,'Units','inches','Position',[1 1 win hin]);   % IMPORTANT
set(fig_ov,'Color','none','InvertHardcopy','off');

% Force printing/export to use full figure canvas (avoid "tight" anchoring)
set(fig_ov,'PaperUnits','inches');
set(fig_ov,'PaperPositionMode','manual');
set(fig_ov,'PaperPosition',[0 0 win hin]);
set(fig_ov,'PaperSize',[win hin]);

% Critical: lock these too (prevents MATLAB from using a "tight inset" origin)
set(fig_ov,'Resize','off');



% ---- MAP axes overlay ----
ax_map_ov = axes('Parent',fig_ov,'Units','normalized','Position',get(ax_map_src,'Position'));
set(ax_map_ov,'Color','none','Box','off','Clipping','off');

% match geometry
try, set(ax_map_ov,'XLim',get(ax_map_src,'XLim')); catch, end
try, set(ax_map_ov,'YLim',get(ax_map_src,'YLim')); catch, end
try, set(ax_map_ov,'DataAspectRatio',get(ax_map_src,'DataAspectRatio')); catch, end
try, set(ax_map_ov,'View',get(ax_map_src,'View')); catch, end

% replicate ticks + tick labels
try
    set(ax_map_ov,'XTick',get(ax_map_src,'XTick'));
    set(ax_map_ov,'YTick',get(ax_map_src,'YTick'));
    set(ax_map_ov,'XTickLabel',get(ax_map_src,'XTickLabel'));
    set(ax_map_ov,'YTickLabel',get(ax_map_src,'YTickLabel'));
    set(ax_map_ov,'XAxisLocation',get(ax_map_src,'XAxisLocation'));
    set(ax_map_ov,'YAxisLocation',get(ax_map_src,'YAxisLocation'));
    set(ax_map_ov,'TickDir',get(ax_map_src,'TickDir'));
    set(ax_map_ov,'TickLabelInterpreter',get(ax_map_src,'TickLabelInterpreter'));
    set(ax_map_ov,'FontSize',get(ax_map_src,'FontSize'));
    set(ax_map_ov,'XColor',get(ax_map_src,'XColor'));
    set(ax_map_ov,'YColor',get(ax_map_src,'YColor'));
catch
end

% If the source had axis off, tick labels are likely empty; that’s fine.
% Don't force axis off here; we want ticks if they exist.
hold(ax_map_ov,'on');

% copy all map text objects (includes gauge labels)
ht = findall(ax_map_src,'Type','text');
for k = 1:numel(ht)
    try
        hnew = copyobj(ht(k), ax_map_ov);
        try, set(hnew,'Clipping','off'); catch, end
    catch
    end
end
hold(ax_map_ov,'off');

% ---- COLORBAR axes overlay ----
% ---- COLORBAR axes overlay (robust find + ticks + label) ----

% 1) robustly find PlotType15 colorbar axes:
ax_cb_src = [];

% (a) preferred: tag
for i = 1:numel(axs)
    tg = "";
    try, tg = string(get(axs(i),'Tag')); catch, end
    if tg == "DCLAW_PLOT15_COLORBAR_AX"
        ax_cb_src = axs(i);
        break
    end
end

% (b) fallback heuristic if tag not found:
% Look for a very thin axes with lots of ticks and no surface children.
if isempty(ax_cb_src)
    bestScore = -inf;
    bestAx = [];
    for i = 1:numel(axs)
        a = axs(i);
        try
            p = get(a,'Position');              % normalized
            xt = get(a,'XTick'); yt = get(a,'YTick');

            % likely colorbar geometry: very thin in one direction
            thin = min(p(3), p(4));
            long = max(p(3), p(4));

            % likely tick pattern: one axis has many ticks, the other usually empty
            nt = max(numel(xt), numel(yt));

            % ignore main map axes: usually large long & not thin
            % (require thin but also decent long)
            if thin < 0.08 && long > 0.20 && nt >= 3
                % score favors thinner + more ticks
                score = (0.08 - thin) * 5 + nt * 0.2;
                if score > bestScore
                    bestScore = score;
                    bestAx = a;
                end
            end
        catch
        end
    end
    ax_cb_src = bestAx;
end

% 2) Create overlay colorbar axes and replicate tick labels
if ~isempty(ax_cb_src) && ishghandle(ax_cb_src)

    ax_cb_ov = axes('Parent',fig_ov,'Units','normalized','Position',get(ax_cb_src,'Position'));
    set(ax_cb_ov,'Color','none','Box',get(ax_cb_src,'Box'),'Layer','top','Clipping','off');

    % Determine orientation from source ticks
    xt = []; yt = [];
    try, xt = get(ax_cb_src,'XTick'); catch, end
    try, yt = get(ax_cb_src,'YTick'); catch, end
    is_vertical = ~isempty(yt) && numel(yt) > 1;

    % Copy common styling
    try, set(ax_cb_ov,'FontSize',get(ax_cb_src,'FontSize')); catch, end
    try, set(ax_cb_ov,'TickLabelInterpreter',get(ax_cb_src,'TickLabelInterpreter')); catch, end
    try, set(ax_cb_ov,'TickDir',get(ax_cb_src,'TickDir')); catch, end
    try, set(ax_cb_ov,'LineWidth',get(ax_cb_src,'LineWidth')); catch, end

    % Ensure tick label colors are not "none"
    try
        xc = get(ax_cb_src,'XColor'); yc = get(ax_cb_src,'YColor');
        if ischar(xc) && strcmpi(xc,'none'), xc = 'k'; end
        if ischar(yc) && strcmpi(yc,'none'), yc = 'k'; end
        set(ax_cb_ov,'XColor',xc,'YColor',yc);
    catch
        % safe fallback
        try, set(ax_cb_ov,'XColor','k','YColor','k'); catch, end
    end

    if is_vertical
        % replicate vertical tick labels
        try, set(ax_cb_ov,'YLim',get(ax_cb_src,'YLim')); catch, end
        try, set(ax_cb_ov,'YDir',get(ax_cb_src,'YDir')); catch, set(ax_cb_ov,'YDir','normal'); end
        try, set(ax_cb_ov,'YTick',get(ax_cb_src,'YTick')); catch, end
        try, set(ax_cb_ov,'YTickLabel',get(ax_cb_src,'YTickLabel')); catch, end
        try, set(ax_cb_ov,'YAxisLocation',get(ax_cb_src,'YAxisLocation')); catch, end
        set(ax_cb_ov,'XTick',[]);
    else
        % replicate horizontal tick labels
        try, set(ax_cb_ov,'XLim',get(ax_cb_src,'XLim')); catch, end
        try, set(ax_cb_ov,'XDir',get(ax_cb_src,'XDir')); catch, set(ax_cb_ov,'XDir','normal'); end
        try, set(ax_cb_ov,'XTick',get(ax_cb_src,'XTick')); catch, end
        try, set(ax_cb_ov,'XTickLabel',get(ax_cb_src,'XTickLabel')); catch, end
        try, set(ax_cb_ov,'XAxisLocation',get(ax_cb_src,'XAxisLocation')); catch, end
        set(ax_cb_ov,'YTick',[]);
    end

    % Copy PlotType15 colorbar label text object (tagged in apply_colorbar)
    hcl = findall(ax_cb_src,'Type','text','Tag','DCLAW_PLOT15_CBAR_LABEL');
    for k = 1:numel(hcl)
        try
            hnew = copyobj(hcl(k), ax_cb_ov);
            try, set(hnew,'Clipping','off'); catch, end
        catch
        end
    end
end


% ---- export ----
%print(fig_ov, [base '_txt'], '-dpdf', '-painters');
set(fig_ov,'InvertHardcopy','off');  % don't force white background on print/export

out_pdf = [base '_txt.pdf'];
exportgraphics(fig_ov, out_pdf, ...
    'ContentType','vector', ...
    'BackgroundColor','none', ...
    'Padding','figure');


close(fig_ov);
set(fig_src,'Units',oldUnits);

function st = stash_axes_decor(ax)
% Save a minimal set of axis decoration properties we will overwrite.
    st = struct();
    st.XColor = ax.XColor;
    st.YColor = ax.YColor;
    st.ZColor = ax.ZColor;
    st.Box = ax.Box;
    st.TickDir = ax.TickDir;
    st.TickLength = ax.TickLength;

    st.XTick = ax.XTick;
    st.YTick = ax.YTick;
    st.ZTick = ax.ZTick;

    st.XTickLabel = ax.XTickLabel;
    st.YTickLabel = ax.YTickLabel;
    st.ZTickLabel = ax.ZTickLabel;
    end

    function restore_axes_decor(ax, st)
    ax.XColor = st.XColor;
    ax.YColor = st.YColor;
    ax.ZColor = st.ZColor;
    ax.Box = st.Box;
    ax.TickDir = st.TickDir;
    ax.TickLength = st.TickLength;

    ax.XTick = st.XTick;
    ax.YTick = st.YTick;
    ax.ZTick = st.ZTick;

    ax.XTickLabel = st.XTickLabel;
    ax.YTickLabel = st.YTickLabel;
    ax.ZTickLabel = st.ZTickLabel;
    end

    function hide_axes_decor(ax)
    % Hide spines + ticks (but keep plotted data).
    ax.Box = 'off';
    ax.XColor = 'none';
    ax.YColor = 'none';
    ax.ZColor = 'none';
    ax.TickLength = [0 0];

    % Optional: if you prefer to keep grid off too
    try, ax.XGrid = 'off'; ax.YGrid = 'off'; ax.ZGrid = 'off'; catch, end
end
