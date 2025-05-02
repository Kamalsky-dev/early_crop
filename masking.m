%%%  MASK AND EXTRACT PIPELINE  –  Sentinel‑2 | Sentinel‑1 | TerraSAR‑X | **LBP**
%  Interactively visualise optical & SAR imagery, toggle crop polygons via
%  a scrollable table and export per‑crop pixel tables (original bands +
%  GLCM features + **local binary pattern (LBP)**) to *.mat.
%
%  Assumptions ------------------------------------------------------------
%  • All rasters & polygons are UTM, 1.25 m resolution.
%  • Polygon file (p_2023.mat) holds ≤ 50 polygons with fields:
%        X   Y   crop_name   apia_code   hex_color   (NaN‑separated)
%  • Sentinel‑2 dir:      ONE 12‑band GeoTIFF (L2A, B01…B12).
%  • Sentinel‑1 dir:      ONE 2‑band GeoTIFF (Band‑1 = VV, Band‑2 = VH).
%  • TerraSAR‑X dir:      ONE 1‑band GeoTIFF (HH).
%  • Each dir also has ONE 10‑band GLCM stack (filename contains ‘glcm’).
%
%  Output -----------------------------------------------------------------
%      One <crop_name>.mat per SELECTED polygon containing a MATLAB table:
%        S2_B01 … S2_B12 | S1_VV S1_VH | GLCM‑VV(10) GLCM‑VH(10) | TSX_HH |
%        GLCM‑HH(10) | **S1_VV_LBP S1_VH_LBP TSX_LBP**
%
%  Author : <Your Name>   •   Last rev.: <YYYY-MM-DD>

%% 1. USER INPUTS ---------------------------------------------------------
[polyFile,polyPath] = uigetfile('*.mat','Select p_2023.mat');
if isequal(polyFile,0)
    error('Polygon file not selected.');
end
load(fullfile(polyPath,polyFile),'p_2023');
poly  = p_2023;  clear p_2023;

imgDir.S2  = "E:\early_crop\common_res\sentinel2_1p25";
imgDir.S1  = "E:\early_crop\common_res\sentinel1_1p25";
imgDir.TSX = "E:\early_crop\common_res\terrasar";
outDir     = "E:\early_crop\common_res\masked";

% 2. CONSTANTS -----------------------------------------------------------
GLCMfeat = {'Contrast','Dissimilarity','Homogeneity','ASM','Energy',...
            'Max','Entropy','Mean','Variance','Correlation'};
S2bands  = {'B01','B02','B03','B04','B05','B06','B07','B08','B08A','B09','B11','B12'};
S1bands  = {'VV','VH'};
TSXbands = {'HH'};

% 3. LOAD ALL RASTERS ----------------------------------------------------
fprintf('\nLoading rasters…\n');
S2  = loadStack(fullfile(imgDir.S2,  '*.tif*'),  'S2',  S2bands,  GLCMfeat);
S1  = loadStack(fullfile(imgDir.S1,  '*.tif*'),  'S1',  S1bands,  GLCMfeat);
TSX = loadStack(fullfile(imgDir.TSX, '*.tif*'),  'TSX', TSXbands, GLCMfeat);
rasters = [S2, S1, TSX];

% 4. COMPUTE LBP TEXTURE IMAGES -----------------------------------------
fprintf('Computing local binary pattern (LBP)…\n');
[rasters, lbpImgs] = appendLBPfeatures(rasters);

% 5. PREP POLYGON COORDS -------------------------------------------------
Npoly = numel(poly);
Xc    = {poly.X};
Yc    = {poly.Y};

% 6. FIGURE + SCROLLABLE TABLE UI (Bands / GLCM) -------------------------
RGB = cat(3, stretchImg(S2(4).data), stretchImg(S2(3).data), stretchImg(S2(2).data));
VV  = stretchImg(S1(1).data);
VH  = stretchImg(S1(2).data);
HH  = stretchImg(TSX(1).data);

f = figure('Name','Imagery & Crops','Units','normalized','Position',[0.03 0.05 0.9 0.9]);

t = tiledlayout(f,2,2,'TileSpacing','compact','Padding','compact');
ax(1) = nexttile; imshow(RGB); title('Sentinel‑2 RGB'); hold on;
ax(2) = nexttile; imshow(VV);  title('S‑1 VV');       hold on;
ax(3) = nexttile; imshow(VH);  title('S‑1 VH');       hold on;
ax(4) = nexttile; imshow(HH);  title('TSX HH');        hold on;
linkaxes(ax,'xy');

axisRef = {S2(4).ref, S1(1).ref, S1(2).ref, TSX(1).ref};
polyH   = gobjects(Npoly,4);
for i = 1:Npoly
    rgb = sscanf(poly(i).hex_color(2:end),'%2x%2x%2x',[1 3])/255;
    for a = 1:4
        [c,rw] = worldToIntrinsic(axisRef{a}, Xc{i}, Yc{i});
        polyH(i,a) = plot(ax(a),c,rw,'Color',rgb,'LineWidth',1.1);
    end
end

names = arrayfun(@(i) sprintf('%s (%s)',poly(i).crop_name,poly(i).apia_code), ...
                 (1:Npoly)','UniformOutput',false);
T = table(true(Npoly,1), names, 'VariableNames',{'Show','Name'});

tbl = uitable(f, ...
    'Data',T, ...
    'ColumnWidth',{50,200}, ...
    'ColumnEditable',[true false], ...
    'Units','normalized', ...
    'Position',[0.82 0.05 0.16 0.9], ...
    'CellEditCallback',@(src,evt)onToggle(src,evt,polyH));

btn = uicontrol(f, ...
    'Style','pushbutton','String','Mask & Save', ...
    'Units','normalized','FontWeight','bold', ...
    'Position',[0.05 0.01 0.3 0.045], ...
    'Callback',@(src,evt)maskSaveFromTable(tbl,poly,rasters,outDir,GLCMfeat));

% 7. SECOND FIGURE – LBP VISUALISATION ----------------------------------
flbp = figure('Name','LBP Textures','Units','normalized','Position',[0.05 0.62 0.6 0.3]);
lt = tiledlayout(flbp,1,2,'TileSpacing','compact','Padding','compact'); % Changed from 1,3 to 1,2
nexttile; imshow(stretchImg(lbpImgs.VV)); title('LBP – S‑1 VV');
nexttile; imshow(stretchImg(lbpImgs.VH)); title('LBP – S‑1 VH');

uiwait(f);

% 8. LOCAL FUNCTIONS ----------------------------------------------------
function onToggle(src,evt,polyH)
    ii    = evt.Indices(1);
    vis   = src.Data.Show(ii);
    states = {'off','on'};
    set(polyH(ii,:), 'Visible', states{vis+1});
end

function maskSaveFromTable(tbl, poly, rasters, outDir, GLCMfeat) %#ok<INUSL>
    sel = find(tbl.Data.Show);
    if isempty(sel), warndlg('No polygons selected'); return; end
    wb = waitbar(0,'Masking & saving…');
    for n = 1:numel(sel)
        k = sel(n);
        featNames = {}; featVals = {};
        for r = 1:numel(rasters)
            R = rasters(r);
            [c,rw] = worldToIntrinsic(R.ref, poly(k).X, poly(k).Y);
            valid  = isfinite(c) & isfinite(rw);
            mask   = poly2mask(c(valid), rw(valid), R.ref.RasterSize(1), R.ref.RasterSize(2));
            vals   = double(R.data(mask));
            % ---------------------------------------- feature name
            if isfield(R,'isLBP') && R.isLBP
                col = sprintf('%s_%s_LBP', R.sensor, R.band);
            elseif R.isGLCM
                col = sprintf('%s_%s_%s', R.sensor, R.band, R.feat);
            else
                if strcmp(R.sensor,'S2')
                    col = sprintf('S2_%s',R.band);
                else
                    col = sprintf('%s_%s',R.sensor,R.band);
                end
            end
            featNames{end+1} = col; %#ok<AGROW>
            featVals{end+1}  = vals; %#ok<AGROW>
        end
        L = min(cellfun(@numel,featVals));
        featVals = cellfun(@(v)v(1:L),featVals,'uni',0);
        dataTbl = table(featVals{:}, 'VariableNames', featNames);
        fname = sprintf('%s(%s).mat', poly(k).crop_name, poly(k).apia_code);
        save(fullfile(outDir, fname), 'dataTbl');
        waitbar(n/numel(sel), wb, sprintf('Saved %s.mat', poly(k).crop_name));
    end
    close(wb); close(gcbf);
end

function S = loadStack(pattern, sensor, bandList, GLCMfeat)
    files = dir(pattern); S = struct([]); idx = 0;
    for f = 1:numel(files)
        fn = files(f).name; fp = fullfile(files(f).folder,fn);
        [A,R] = readgeoraster(fp);
        isGLCM = contains(lower(fn),'glcm'); nb = size(A,3);
        for b = 1:nb
            idx = idx + 1;
            S(idx).sensor = sensor;
            S(idx).ref    = R;
            S(idx).isGLCM = isGLCM;
            S(idx).isLBP  = false;   % default
            S(idx).data   = A(:,:,b);
            if isGLCM
                pol = regexp(lower(fn),'vv|vh|hh','match','once');
                if isempty(pol), pol = bandList{1}; end
                S(idx).band = upper(pol);
                S(idx).feat = GLCMfeat{b};
            else
                if b <= numel(bandList)
                    S(idx).band = bandList{b};
                else
                    S(idx).band = sprintf('Band%02d',b);
                end
                S(idx).feat = '';
            end
        end
    end
end

function [rasters, lbpImgs] = appendLBPfeatures(rasters)
    lbpImgs = struct();
    idx = numel(rasters);

    % ----- Sentinel‑1 VV
    vvIdx = find(strcmp({rasters.sensor},'S1') & strcmp({rasters.band},'VV') & ~[rasters.isGLCM]);
    if ~isempty(vvIdx)
        lbpVV = calcLBP(rasters(vvIdx).data);
        lbpImgs.VV = lbpVV;
        idx = idx + 1;
        rasters(idx) = rasters(vvIdx); % duplicate metadata
        rasters(idx).data   = lbpVV;
        rasters(idx).isGLCM = false;
        rasters(idx).isLBP  = true;
    end

    % ----- Sentinel‑1 VH
    vhIdx = find(strcmp({rasters.sensor},'S1') & strcmp({rasters.band},'VH') & ~[rasters.isGLCM]);
    if ~isempty(vhIdx)
        lbpVH = calcLBP(rasters(vhIdx).data);
        lbpImgs.VH = lbpVH;
        idx = idx + 1;
        rasters(idx) = rasters(vhIdx);
        rasters(idx).data   = lbpVH;
        rasters(idx).isGLCM = false;
        rasters(idx).isLBP  = true;
    end

    % ----- TerraSAR‑X HH (Commented out)
    % hhIdx = find(strcmp({rasters.sensor},'TSX') & strcmp({rasters.band},'HH') & ~[rasters.isGLCM]);
    % if ~isempty(hhIdx)
    %     lbpHH = calcLBP(rasters(hhIdx).data);
    %     lbpImgs.HH = lbpHH; % Keep this if you still need the image for other purposes, otherwise remove
    %     idx = idx + 1;
    %     rasters(idx) = rasters(hhIdx);
    %     rasters(idx).data   = lbpHH;
    %     rasters(idx).isGLCM = false;
    %     rasters(idx).isLBP  = true;
    % end
end

function L = calcLBP(I)
    % Fast 3x3 local binary pattern (unsigned, clockwise from top‑left).
    I = double(I);
    [rows,cols] = size(I);
    L = zeros(rows,cols,'uint8');
    offsets = [ -1 -1; -1 0; -1 1; 0 1; 1 1; 1 0; 1 -1; 0 -1];
    weights  = uint8(2.^(7:-1:0));
    for k = 1:8
        rIdx = 2+offsets(k,1) : rows-1+offsets(k,1);
        cIdx = 2+offsets(k,2) : cols-1+offsets(k,2);
        cmp  = I(rIdx, cIdx) >= I(2:rows-1, 2:cols-1);
        L(2:rows-1,2:cols-1) = L(2:rows-1,2:cols-1) + uint8(cmp) .* weights(k);
    end
end

function I = stretchImg(I)
    I = double(I);
    p = prctile(I(:),[1 99]);
    I = (I - p(1)) / (p(2) - p(1));
    I(I<0)=0; I(I>1)=1;
end
