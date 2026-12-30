#include "CG.hpp"
#include "ComputeSYMGS_ref.hpp"
#include "mytimer.hpp"

#include <cstdio>
#include <cstdlib>
#include <vector>

#define CG_SYMBOL "_Z2CGRK19SparseMatrix_STRUCTR13CGData_STRUCTRK13Vector_STRUCTRS4_idRiRdS9_Pdb"
#define SYMGS_SYMBOL "_Z16ComputeSYMGS_refRK19SparseMatrix_STRUCTRK13Vector_STRUCTRS2_"

int OriginalCG(const SparseMatrix &, CGData &, const Vector &, Vector &, int, double,
               int &, double &, double &, double *, bool) asm("__real_" CG_SYMBOL);
int TimedCG(const SparseMatrix &, CGData &, const Vector &, Vector &, int, double,
            int &, double &, double &, double *, bool) asm("__wrap_" CG_SYMBOL);
int OriginalSYMGS(const SparseMatrix &, const Vector &, Vector &) asm("__real_" SYMGS_SYMBOL);
int TimedSYMGS(const SparseMatrix &, const Vector &, Vector &) asm("__wrap_" SYMGS_SYMBOL);

namespace {
struct Level {
  const SparseMatrix * matrix;
  int nx, ny, nz;
  int rows;
  int callsPerIteration;
  unsigned long long calls;
  double seconds;
};

std::vector<Level> levels;
bool inMeasuredCG = false;
unsigned long long cgSets = 0;
unsigned long long cgIterations = 0;
unsigned long long untrackedCalls = 0;

void PrintTimings() {
  std::fprintf(stderr, "SYMGS_SCOPE sets=%llu iterations=%llu untracked=%llu\n",
               cgSets, cgIterations, untrackedCalls);
  for (std::size_t i = 0; i < levels.size(); ++i) {
    const Level & level = levels[i];
    std::fprintf(stderr, "SYMGS_LEVEL level=%zu grid=%dx%dx%d rows=%d"
                 " calls_per_iteration=%d calls=%llu seconds=%.12f\n",
                 i, level.nx, level.ny, level.nz, level.rows, level.callsPerIteration,
                 level.calls, level.seconds);
  }
}
}

int TimedCG(const SparseMatrix & a, CGData & data, const Vector & b, Vector & x,
            int maxIter, double tolerance, int & niters, double & normr,
            double & normr0, double * times, bool precondition) {
  // main.cpp passes zero tolerance only in its timed optimized CG loop.
  const bool collect = precondition && tolerance == 0.0;
  if (collect && levels.empty()) {
    for (const SparseMatrix * level = &a; level; level = level->Ac) {
      const MGData * mg = level->mgData;
      levels.push_back({level, level->geom->nx, level->geom->ny, level->geom->nz,
                        level->localNumberOfRows,
                        mg ? mg->numberOfPresmootherSteps + mg->numberOfPostsmootherSteps : 1,
                        0, 0.0});
    }
    if (std::atexit(PrintTimings) != 0) std::abort();
  }
  const bool previous = inMeasuredCG;
  inMeasuredCG = collect;
  int result = OriginalCG(a, data, b, x, maxIter, tolerance, niters, normr,
                          normr0, times, precondition);
  inMeasuredCG = previous;
  if (collect) {
    ++cgSets;
    cgIterations += niters;
  }
  return result;
}

int TimedSYMGS(const SparseMatrix & a, const Vector & r, Vector & x) {
  if (inMeasuredCG) {
    for (Level & level : levels) {
      if (level.matrix == &a) {
        const double start = mytimer();
        int result = OriginalSYMGS(a, r, x);
        level.seconds += mytimer() - start;
        ++level.calls;
        return result;
      }
    }
    ++untrackedCalls;
  }
  return OriginalSYMGS(a, r, x);
}
