function write_plot_geometry_geojson(runid, extent, crs, G)
%WRITE_PLOT_GEOMETRY_GEOJSON Write bbox polygon + optional gauges to GeoJSON.
%
% extent: struct with xmin,ymin,xmax,ymax
% crs: string like 'EPSG:3740' or ''
% G: gauges cache struct (from build_gauges_cache) or [].

if nargin < 4, G = []; end
if nargin < 3, crs = ''; end

out = fullfile(runid, 'plot_geometry.geojson');

xmin = extent.xmin; ymin = extent.ymin;
xmax = extent.xmax; ymax = extent.ymax;

% FeatureCollection
fc = struct();
fc.type = 'FeatureCollection';
fc.features = {};

% Optional CRS (GeoJSON RFC 7946 discourages "crs", but for internal/GIS use it can be handy)
% If you want to stay strict RFC 7946, omit this field and just put crs in properties.
if ~isempty(crs)
    fc.crs = struct('type','name','properties',struct('name',crs));
end

% --- BBOX polygon feature ---
bbox = struct();
bbox.type = 'Feature';
bbox.properties = struct('name','plot_extent','xmin',xmin,'ymin',ymin,'xmax',xmax,'ymax',ymax);
bbox.geometry = struct();
bbox.geometry.type = 'Polygon';
bbox.geometry.coordinates = { [ ...
    xmin ymin; ...
    xmax ymin; ...
    xmax ymax; ...
    xmin ymax; ...
    xmin ymin ] };

fc.features{end+1} = bbox;

% --- Gauges as Point features ---
if ~isempty(G) && isstruct(G) && isfield(G,'show') && G.show && isfield(G,'x') && ~isempty(G.x)
    for i = 1:numel(G.x)
        feat = struct();
        feat.type = 'Feature';
        props = struct();
        props.kind = 'gauge';
        props.id = G.id{i};
        props.label = G.label{i};
        props.label_dx = G.dx(i);
        props.label_dy = G.dy(i);
        feat.properties = props;

        feat.geometry = struct();
        feat.geometry.type = 'Point';
        feat.geometry.coordinates = [G.x(i), G.y(i)];

        fc.features{end+1} = feat;
    end
end

% Pretty JSON if available; otherwise compact
try
    jtxt = jsonencode(fc, 'PrettyPrint', true);
catch
    jtxt = jsonencode(fc);
end

fid = fopen(out,'w');
if fid < 0
    error('write_plot_geometry_geojson: Could not open %s', out);
end
fprintf(fid,'%s\n', jtxt);
fclose(fid);

end
