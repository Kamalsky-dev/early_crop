function update_apia_code(shpFolder, labelsMatFile, outMatFile)
%UPDATE_APIA_CODE Correct the apia_code field in p_2023 struct using shapefile names.
%
%   update_apia_code(SHPPATH) searches for polygon shapefiles in the folder
%   SHPPATH, compares their geometries to those stored in the struct p_2023
%   inside labels.mat, fixes the apia_code entries by replacing the old
%   value (e.g., "108") with the full shapefile stem (e.g., "24_108"), and
%   saves the corrected data to labels_new.mat.  The original labels.mat is
%   left untouched.
%
%   update_apia_code(SHPPATH, LABELSFILE, OUTFILE) lets you choose custom
%   MATLAB MAT‑files for input and output.
%
% Example
% -------
%   update_apia_code('C:\GIS\corn_shapes');
%
% Author: ChatGPT · OpenAI
% Date  : 29‑Apr‑2025

% --------------------------- argument handling ---------------------------
if nargin < 2 || isempty(labelsMatFile)
    labelsMatFile = 'labels.mat';
end
if nargin < 3 || isempty(outMatFile)
    outMatFile    = 'labels_new.mat';
end
if nargin < 1 || isempty(shpFolder)
    error('First input must be a folder that contains *.shp files.');
end

% Numerical tolerance for coordinate comparisons (map units)
tol = 1e-6;

fprintf('[%s] update_apia_code started...\n', datestr(now,31));

% --------------------------- validate folder -----------------------------
if ~isfolder(shpFolder)
    error('Folder "%s" does not exist.', shpFolder);
end

% --------------------------- find shapefiles ----------------------------
shpFiles = dir(fullfile(shpFolder,'*.shp'));
if isempty(shpFiles)
    error('No \*.shp files found in "%s".', shpFolder);
end
fprintf('Found %d shapefiles in "%s".\n', numel(shpFiles), shpFolder);

% ---------------------------- load labels --------------------------------
try
    lbl = load(labelsMatFile);
    fprintf('Loaded "%s" successfully.\n', labelsMatFile);
catch ME
    error('Cannot load "%s": %s', labelsMatFile, ME.message);
end

if ~isfield(lbl,'p_2023')
    error('Variable "p_2023" is missing from "%s".', labelsMatFile);
end
p = lbl.p_2023;

req = {'X','Y','apia_code'};
for k = 1:numel(req)
    if ~isfield(p,req{k})
        error('Field "%s" missing in p_2023.', req{k});
    end
end

nRecords     = numel(p);
updatedMask  = false(1,nRecords);

% ---------------------- pre‑compute bounding boxes -----------------------
bboxP = nan(nRecords,4); % [xmin xmax ymin ymax]
for k = 1:nRecords
    x = p(k).X(:); y = p(k).Y(:);
    nanIdx = ~(isnan(x) | isnan(y));
    bboxP(k,:) = [min(x(nanIdx)) max(x(nanIdx)) min(y(nanIdx)) max(y(nanIdx))];
end

% --------------------------- main loop -----------------------------------
for i = 1:numel(shpFiles)
    shpPath = fullfile(shpFiles(i).folder, shpFiles(i).name);
    shpStem = erase(shpFiles(i).name,'.shp'); % e.g. 24_108
    fprintf('(%d/%d) %s\n', i, numel(shpFiles), shpFiles(i).name);

    % read shapefile -------------------------------------------------------
    try
        s = shaperead(shpPath);
    catch ME
        warning('  ** Unable to read %s (skipped): %s', shpFiles(i).name, ME.message);
        continue
    end
    if numel(s) ~= 1
        warning('  ** %s contains %d shapes, expected 1. Skipped.', shpFiles(i).name, numel(s));
        continue
    end

    xs = s.X(:); ys = s.Y(:);

    % Build its bounding box
    bb  = [min(xs(~isnan(xs))) max(xs(~isnan(xs))) ...
           min(ys(~isnan(ys))) max(ys(~isnan(ys)))] ;

    % quick candidates (bbox match within tol)
    cand = find(all(abs(bboxP - bb) < tol, 2));
    if isempty(cand)
        cand = 1:nRecords;    % fallback: exhaustive search
    end

    match = [];
    for idx = cand'
        if sameGeom(p(idx).X, p(idx).Y, xs, ys, tol)
            match(end+1) = idx; %#ok<AGROW>
        end
    end

    if isempty(match)
        warning('  ** No geometry match for %s.', shpFiles(i).name);
        continue
    end
    if numel(match) > 1
        warning('  ** %s matches %d records. Using first.', shpFiles(i).name, numel(match));
    end

    recIdx = match(1);
    p(recIdx).apia_code = shpStem;
    updatedMask(recIdx) = true;
    fprintf('      -> updated p_2023(%d).apia_code = "%s"\n', recIdx, shpStem);
end

% --------------------------- summary -------------------------------------
fprintf('\nSummary: updated %d / %d apia_code entries.\n', nnz(updatedMask), nRecords);
if any(~updatedMask)
    fprintf('  Warning: %d records in p_2023 were not matched.\n', nnz(~updatedMask));
end

% ---------------------------- save ---------------------------------------
lbl.p_2023 = p; %#ok<STRNU>
try
    save(outMatFile,'-struct','lbl','-v7.3');
    fprintf('Saved updated data to "%s".\n', outMatFile);
catch ME
    error('Failed to save "%s": %s', outMatFile, ME.message);
end
fprintf('Finished update_apia_code.\n');
end

% ========================================================================
function tf = sameGeom(X1, Y1, X2, Y2, tol)
%SAMEGEOM  Compare two polygons (possibly NaN‑delimited multipart) within tol.
%   Returns TRUE if coordinate lists are identical within tolerance. NaN
%   positions must also align.  X/Y may be row or column vectors; they are
%   treated as column vectors internally.

X1 = X1(:); Y1 = Y1(:);  % force column vectors
X2 = X2(:); Y2 = Y2(:);

nan1 = isnan(X1) | isnan(Y1);
nan2 = isnan(X2) | isnan(Y2);

% quick tests --------------------------------------------------------------
if numel(X1) ~= numel(X2)
    tf = false; return; end
if any(nan1 ~= nan2)
    tf = false; return; end

idx = ~nan1;                         % indices of real vertices
if ~all(abs(X1(idx) - X2(idx)) < tol, 'all')
    tf = false; return; end
if ~all(abs(Y1(idx) - Y2(idx)) < tol, 'all')
    tf = false; return; end

tf = true;
end
