% MAKEFRAMEPDF produces a .pdf file of the current frame.
% Mirrors MAKEFRAMEPNG naming: frame00000.pdf, frame00001.pdf, etc.
%
% Expects variable Frame in workspace.
%
% Reads (optionally) from base workspace:
%   plotcfg.figure.save.pdf_mode = "image" | "vector" | "hybrid_text"
%   plotcfg.figure.save.pdf_hybrid.merge_now  (bool, hybrid_text only)
%   plotcfg.figure.save.pdf_hybrid.keep_parts (bool, hybrid_text only)
%
% Output:
%   - image:       frame00000.pdf
%   - vector:      frame00000.pdf
%   - hybrid_text: frame00000_bg.pdf + frame00000_txt.pdf
%                 and (if merge_now) frame00000.pdf

framest = num2str(Frame);
while(size(framest,2))<5
    framest = ['0',framest];
end
fname = ['frame' framest];      % no extension

fig = gcf;

% ---------------- defaults ----------------
pdf_mode   = "image";
merge_now  = false;
keep_parts = true;

% ---------------- read plotcfg ----------------
try
    if evalin('base','exist(''plotcfg'',''var'')')
        pc = evalin('base','plotcfg');
        if isstruct(pc) && isfield(pc,'figure') && isstruct(pc.figure) && ...
                isfield(pc.figure,'save') && isstruct(pc.figure.save)

            savecfg = pc.figure.save;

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
        print(fig, fname, '-dpdf', '-opengl');

    case "vector"
        outfile = [fname '.pdf'];
        if exist('exportgraphics','file') == 2
            try
                exportgraphics(fig, outfile, 'ContentType','vector');
                set(fig,'Units',oldUnits);
                return
            catch
            end
        end
        print(fig, fname, '-dpdf', '-painters');

    case "hybrid_text"
        bgbase = [fname '_bg'];
        bgpdf  = [bgbase '.pdf'];
        txtpdf = [fname '_txt.pdf'];

        % 1) background raster PDF WITHOUT text/ticks
        st = plot15_hide_all_text(fig);   % capture/disable
        print(fig, bgbase, '-dpdf', '-opengl');
        plot15_restore_all_text(fig, st); % restore

        % 2) vector text overlay PDF (ticks + labels included by updated overlay script)
        makeframepdf_overlay;             % -> frame00000_txt.pdf

        % 3) merge optionally
        if merge_now
            makeframepdf_merge;
            if ~keep_parts
                try, delete(bgpdf); catch, end
                try, delete(txtpdf); catch, end
            end
        end
end

set(fig,'Units',oldUnits);

function st = plot15_hide_all_text(fig)
% Hide all text objects + blank tick labels/axis labels for background export.
st = struct();
st.text = findall(fig,'Type','text');
st.text_visible = get(st.text,'Visible');
set(st.text,'Visible','off');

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

    % Blank tick labels (do NOT turn axis off; just blank labels)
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
    if isfield(st,'text') && ~isempty(st.text)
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
