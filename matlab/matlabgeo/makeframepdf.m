% MAKEFRAMEPDF produces a .pdf file of the current frame.
% Mirrors MAKEFRAMEPNG naming: frame00000.pdf, frame00001.pdf, etc.
%
% Expects variable Frame in workspace.
%
% Reads (optionally) from base workspace:
%   plotcfg.figure.save.pdf_mode = "image" | "vector" | "hybrid_text"
% If missing, defaults to "image".
%
% Output:
%   - image:       frame00000.pdf
%   - hybrid_text: frame00000_bg.pdf  (raster) and frame00000.pdf (final = bg for now)
%                 (you'll later add overlay merge to replace final)

framest = num2str(Frame);
while(size(framest,2))<5
    framest = ['0',framest];
end
fname = ['frame' framest];      % no extension

fig = gcf;

% ---------------- determine pdf_mode ----------------
pdf_mode = "image";
try
    if evalin('base','exist(''plotcfg'',''var'')')
        pc = evalin('base','plotcfg');
        if isstruct(pc) && isfield(pc,'figure') && isstruct(pc.figure) && ...
                isfield(pc.figure,'save') && isstruct(pc.figure.save)
            if isfield(pc.figure.save,'pdf_mode') && ~isempty(pc.figure.save.pdf_mode)
                pdf_mode = lower(string(pc.figure.save.pdf_mode));
            elseif isfield(pc.figure.save,'pdf_content_type') && ~isempty(pc.figure.save.pdf_content_type)
                % backward-ish mapping if you still use pdf_content_type
                ct = lower(string(pc.figure.save.pdf_content_type));
                if ct == "vector", pdf_mode = "vector"; else, pdf_mode = "image"; end
            end
        end
    end
catch
end
if pdf_mode ~= "image" && pdf_mode ~= "vector" && pdf_mode ~= "hybrid_text"
    pdf_mode = "image";
end

% ---------------- page = figure (WYSIWYG, no scrunching) ----------------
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
    case "vector"
        % WARNING: may be slow/hang for complex scenes.
        % Prefer exportgraphics if available.
        outfile = [fname '.pdf'];
        if exist('exportgraphics','file') == 2
            try
                exportgraphics(fig, outfile, 'ContentType','vector');
                set(fig,'Units',oldUnits);
                return
            catch
                % fall back
            end
        end
        print(fig, fname, '-dpdf', '-painters');  % no bestfit: page already set

    case "hybrid_text"
        % For now: write background raster PDF. Overlay merge is a later step.
        bgname = [fname '_bg'];         % no extension
        print(fig, bgname, '-dpdf', '-opengl');   % fast raster PDF
        % Also provide a default "final" pdf equal to bg until overlay is implemented:
        copyfile([bgname '.pdf'], [fname '.pdf']);

    otherwise % "image"
        print(fig, fname, '-dpdf', '-opengl');    % fast raster PDF
end

set(fig,'Units',oldUnits);
