-- Makes the Python cells of selected notebooks runnable in the browser.
--
-- Notebooks listed under `course: live-notebooks:` in _quarto.yml get each
-- code cell turned into a quarto-live (Pyodide) editor with a Run Code button.
-- Their saved outputs are dropped: students see the output of their own run.
-- Other notebooks are left as they are (static code + saved outputs).
--
-- Data files that sit next to the notebook and are named in its code
-- (e.g. pd.read_csv('websites.csv')) are copied into the browser's Python,
-- so they can be read as usual. The files must also be published with the
-- site: add them under `resources:` in _quarto.yml. Jupyter-only lines such as
-- `%matplotlib inline` or `!pip install x` are removed from the editors.
--
-- Do not list notebooks that need shap, lime, ollama, nltk or
-- pandas_profiling, or data files that are not in the repository.

local DATA_EXT = { csv = true, tsv = true, pkl = true, pickle = true,
                   json = true, jsonl = true, txt = true, xlsx = true, gz = true }
local MAX_BYTES = 5 * 1024 * 1024   -- skip bigger files: slow page loads

-- Packages to install in the browser when a notebook imports them
-- (import name -> package name). pandas, numpy and matplotlib load by themselves.
local PACKAGES = { seaborn = "seaborn", sklearn = "scikit-learn",
                   statsmodels = "statsmodels", scipy = "scipy" }

local function relpath()
  local input = quarto.doc.input_file or ""
  local root = quarto.project.directory
  if root and input:sub(1, #root) == root then
    return input:sub(#root + 2)
  end
  return input
end

local function is_listed(meta)
  local course = meta.course or {}
  local list = course["live-notebooks"]
  if not list then return false end
  -- Quarto rewrites these paths relative to the page ("../../1_DA1/x"),
  -- so strip leading "./" and "../" before comparing.
  local function norm(s) return (s:gsub("^[%./]+", "")) end
  local rel = norm(relpath())
  for _, item in ipairs(list) do
    if norm(pandoc.utils.stringify(item)) == rel then return true end
  end
  return false
end

local function convert_cell(div)
  if not div.classes:includes("cell") then return nil end
  local blocks = pandoc.List()
  for _, b in ipairs(div.content) do
    if b.t == "CodeBlock" and b.classes:includes("python") then
      local missing = b.text:match("import%s+(pandas_profiling)") or
                      b.text:match("from%s+(pandas_profiling)") or
                      b.text:match("import%s+(shap)") or b.text:match("import%s+(lime)") or
                      b.text:match("import%s+(ollama)") or b.text:match("import%s+(nltk)")
      if missing then
        blocks:insert(pandoc.RawBlock("html",
          '<p class="nb-hint"><i class="bi bi-info-circle"></i> This cell uses <code>' ..
          missing .. '</code>, which is not available in the browser. ' ..
          'Run it in Jupyter or Colab instead.</p>'))
      end
      if b.text:match("input%(") then
        blocks:insert(pandoc.RawBlock("html",
          '<p class="nb-hint"><i class="bi bi-info-circle"></i> This cell asks ' ..
          'for keyboard input with <code>input()</code>, which does not work ' ..
          'in the browser. Run it in Jupyter or Colab instead.</p>'))
      end
      -- Jupyter magics and shell commands are not Python
      b.text = b.text:gsub("[^\n]*", function(line)
        if line:match("^%s*[%%!]") then return "" end
      end):gsub("^\n+", "")
      b.classes = pandoc.List({ "pyodide" })
      blocks:insert(b)
    elseif b.t == "Div" and b.classes:find_if(function(c)
          return c:match("^cell%-output") end) then
      -- drop the saved output
    else
      blocks:insert(b)
    end
  end
  return blocks
end

-- Data files in the notebook's folder whose names appear in its code.
local function data_files(doc)
  local code = {}
  doc:walk({ CodeBlock = function(b) table.insert(code, b.text) end })
  code = table.concat(code, "\n")
  local dir = pandoc.path.directory(quarto.doc.input_file)
  local found, seen = pandoc.List(), {}
  for name in code:gmatch("['\"]([%w_%.%-]+)['\"]") do
    local ext = name:match("%.(%w+)$")
    if ext and DATA_EXT[ext:lower()] and not seen[name] then
      seen[name] = true
      local f = io.open(pandoc.path.join({ dir, name }), "rb")
      if f then
        local size = f:seek("end")
        f:close()
        if size <= MAX_BYTES then found:insert(name) end
      end
    end
  end
  return found
end

-- Browser packages for the modules the notebook imports.
local function packages(doc)
  local found, seen = pandoc.List(), {}
  doc:walk({ CodeBlock = function(b)
    for line in b.text:gmatch("[^\n]+") do
      local mod = line:match("^%s*import%s+([%w_]+)") or
                  line:match("^%s*from%s+([%w_]+)")
      local pkg = mod and PACKAGES[mod]
      if pkg and not seen[pkg] then
        seen[pkg] = true
        found:insert(pkg)
      end
    end
  end })
  return found
end

function Pandoc(doc)
  if not (quarto.doc.input_file or ""):match("%.ipynb$") then return nil end
  if not is_listed(doc.meta) then return nil end
  local pkgs = packages(doc)
  if #pkgs > 0 then
    local pyodide = doc.meta.pyodide or pandoc.MetaMap({})
    local list = pandoc.MetaList({})
    for _, name in ipairs(pkgs) do list:insert(pandoc.MetaString(name)) end
    pyodide.packages = list
    doc.meta.pyodide = pyodide
  end
  local files = data_files(doc)
  if #files > 0 then
    local pyodide = doc.meta.pyodide or pandoc.MetaMap({})
    local list = pandoc.MetaList({})
    for _, name in ipairs(files) do
      list:insert(pandoc.MetaString(name))
    end
    pyodide.resources = list
    doc.meta.pyodide = pyodide
  end
  return doc:walk({ Div = convert_cell })
end
