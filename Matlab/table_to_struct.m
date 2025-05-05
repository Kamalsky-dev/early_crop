% convert_tables_to_struct.m
% -------------------------------------------------------------------------
% Converts MATLAB tables saved as "dataTbl" in .mat files into plain structs
% and saves them with the same filenames in a separate output folder.
%
% 1. USER INPUTS
%    - inputDir:  Folder containing the .mat files with "dataTbl".
%    - outputDir: Destination folder for the converted .mat files.
resolution = "10m";

% base folder for this resolution
baseDir = fullfile("E:","early_crop","common_res", "resolution_" + resolution);
inputDir = fullfile(baseDir, "masked_" + resolution);
outputDir = fullfile(baseDir, "masked_struct_" + resolution); 

% Validate and prepare folders
if ~isfolder(inputDir)
    error('Input directory does not exist: %s', inputDir);
end
if ~isfolder(outputDir)
    mkdir(outputDir);
    fprintf('Created output directory: %s\n', outputDir);
end

% 2. LIST ALL .mat FILES IN INPUT DIRECTORY
files = dir(fullfile(inputDir, '*.mat'));
if isempty(files)
    error('No .mat files found in %s', inputDir);
end

% 3. LOOP THROUGH FILES AND CONVERT
for k = 1:numel(files)
    inName  = files(k).name;
    inPath  = fullfile(inputDir, inName);
    fprintf('Processing %s...\n', inName);
    
    % Load only the table variable
    data = load(inPath, 'dataTbl');
    if ~isfield(data, 'dataTbl')
        warning('Skipping %s: no variable ''dataTbl'' found.\n', inName);
        continue;
    end
    tbl = data.dataTbl;
    
    % Convert MATLAB table to a scalar struct (fields = column names)
    S = table2struct(tbl, 'ToScalar', true);
    
    % Save the struct fields as top-level variables in the new .mat
    outPath = fullfile(outputDir, inName);
    save(outPath, 'S', '-v7');
end

fprintf('All files processed and saved to %s\n', outputDir);
